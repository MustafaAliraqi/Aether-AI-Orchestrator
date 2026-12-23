"""Local LLM Leaderboard (OpenEvals) public JSON source — no API key required.

Space: https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard
The leaderboard runs agentic benchmarks (DeepSWE, Terminal-Bench 2.1 / 4.1 subset, PLE)
in Harbor sandboxes on Hugging Face Jobs and publishes downloadable JSON tables.
"""
import asyncio
import re
from datetime import UTC, datetime

import httpx

from aether.sources.base import BenchmarkSource, SourceRecord, SourceResult, normalize

SPACE_URL = "https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard"
DEFAULT_BASE_URL = f"{SPACE_URL}/resolve/main"
BOARD_FILES = {
    "index": "index.json",
    "results": "results.json",
    "tb21": "tb21.json",
    "tb41": "tb41.json",
    "ple": "ple.json",
}


def _num(value) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _updated_date(meta: dict[str, list]) -> str:
    dates = []
    for entries in meta.values():
        for entry in entries or []:
            if entry.get("label") != "updated":
                continue
            match = re.search(r"\d{4}-\d{2}-\d{2}", str(entry.get("value") or ""))
            if match:
                dates.append(match.group(0))
    return max(dates) if dates else datetime.now(UTC).date().isoformat()


def is_base_variant(model_name: str, quant: str, base_model: str) -> bool:
    """True when the row is a plain quant/serving variant of base_model, not a fine-tune.

    Example: "Qwen4 Q8_0 (llama.cpp, default)" with quant "Q8_0" and base
    "Qwen4-35B-A3B" is a base variant; "Qwen4 ThinkingCap FP8 (vLLM, xhigh)" is not.
    """
    if not base_model:
        return False
    head = model_name.split("(", 1)[0].strip()
    if quant:
        head = re.sub(re.escape(quant), " ", head, flags=re.IGNORECASE)
    head = " ".join(head.split()).lower()
    base = base_model.lower().strip()
    return bool(head) and (head == base or base.startswith((head + "-", head + " ")))


def _canon_label(label: str) -> str:
    """Model label without the trailing agent-harness tag, e.g. ', Pi' or ', terminus-2'."""
    return re.sub(r",\s*(?:Pi|terminus-2|mini-swe-agent)(?=\))", "", label.strip()).lower()


def parse_leaderboard(boards: dict[str, list[dict]], meta: dict[str, list] | None = None,
                      observed_at: str | None = None) -> list[SourceRecord]:
    """Join the Space's JSON tables by model label and return normalised SourceRecords.

    Null scores stay absent (never zero). Metrics keep published 0-100 values in ``raw``
    and min-max normalised 0..1 values in ``metrics``. Benchmark evaluation cost
    (GPU rental / per-task cost) is deliberately NOT turned into token prices or tok/s.
    """
    meta = meta or {}
    observed = observed_at or _updated_date(meta)
    results_by = {r["model"]: r for r in boards.get("results", []) if r.get("model")}
    canon_counts: dict[str, int] = {}
    for r in boards.get("results", []):
        if r.get("model"):
            canon_counts[_canon_label(r["model"])] = canon_counts.get(_canon_label(r["model"]), 0) + 1
    results_by_canon = {
        _canon_label(r["model"]): r for r in boards.get("results", [])
        if r.get("model") and canon_counts[_canon_label(r["model"])] == 1
    }
    t21_by = {r["model"]: r for r in boards.get("tb21", []) if r.get("model")}
    t41_by = {r["model"]: r for r in boards.get("tb41", []) if r.get("model")}
    ple_by = {r["model"]: r for r in boards.get("ple", []) if r.get("model")}
    index_by_model = {r["model"]: r for r in boards.get("index", []) if r.get("model")}

    ordered_keys = dict.fromkeys(
        key for name in ("tb21", "tb41", "ple", "results", "index")
        for key in (r.get("model") for r in boards.get(name, [])) if key
    )
    records: list[SourceRecord] = []
    for key in ordered_keys:
        t21, t41, ple = t21_by.get(key, {}), t41_by.get(key, {}), ple_by.get(key, {})
        idx = index_by_model.get(key, {})
        ds_name = idx.get("deepswe_model") or ""
        ds = (results_by.get(ds_name) or results_by.get(key)
              or results_by_canon.get(_canon_label(key)) or {})

        deepswe = _num(ds.get("pass_rate"))
        if deepswe is None:
            deepswe = _num(idx.get("deepswe"))  # fallback when index links no board row
        raw = {}
        for metric, value in (("llb:deepswe", deepswe),
                              ("llb:tb21", _num(t21.get("tb21_score"))),
                              ("llb:tb41", _num(t41.get("tb41_score"))),
                              ("llb:ple", _num(ple.get("ple_score")))):
            if value is not None:
                raw[metric] = value
        if not raw:
            continue  # running/unpublished rows carry no usable score yet

        model_label = str(t21.get("model") or t41.get("model") or ds.get("model") or key)
        quant = str(t21.get("quant") or ds.get("quant") or t41.get("quant") or "")
        base = str(t21.get("base_model") or ds.get("base_model") or t41.get("base_model")
                   or t21.get("family") or ds.get("family") or "")
        engine = str(t21.get("engine") or ds.get("engine") or t41.get("engine") or "")

        exact_aliases = set()
        for row in (t21, t41, ds):
            if row.get("repo"):
                exact_aliases.add(str(row["repo"]))
        # Exact HF repos match by full string only; their repo names often omit fine-tune
        # words (e.g. ORG/Qwen4-35B-A3B-GGUF for a QAT fine-tune) and must not pollute core matching.
        aliases = set()
        if is_base_variant(model_label, quant, base):
            aliases.add(base)
            head = model_label.split("(", 1)[0].strip()
            if quant:
                head = re.sub(re.escape(quant), " ", head, flags=re.IGNORECASE)
            head = " ".join(head.split())
            if head:
                aliases.add(head)

        records.append(SourceRecord(
            source="local_llm_leaderboard", name=model_label, aliases=sorted(a for a in aliases if a),
            exact_aliases=sorted(exact_aliases), creator=(t21.get("org") or ds.get("org")) or None,
            observed_at=observed, raw=raw,
            open_weights=None if engine == "API" else True,
        ))
    normalize(records)
    return records


class LocalLLMLeaderboardSource(BenchmarkSource):
    name = "local_llm_leaderboard"
    label = "Local LLM Leaderboard"
    url = SPACE_URL
    attribution = "Data: Local LLM Leaderboard by OpenEvals (huggingface.co/spaces/OpenEvals/local-llm-leaderboard)"
    license_note = ("Free public JSON files, no API key or rate-limited key tier. The Space card declares "
                    "no license; credit OpenEvals and link back. Benchmark datasets keep their own licenses.")

    def __init__(self, base_url: str = DEFAULT_BASE_URL, transport=None):
        base = (base_url or DEFAULT_BASE_URL).rstrip("/")
        if "huggingface.co/spaces/" in base and "/resolve/" not in base:
            base += "/resolve/main"
        self.base_url, self.transport = base, transport

    async def _fetch_board(self, client: httpx.AsyncClient, filename: str) -> tuple[list[dict], list]:
        response = await client.get(f"{self.base_url}/{filename}")
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("rows") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError(f"{filename} did not contain a rows array")  # noqa: TRY004 - malformed payload
        return rows, payload.get("meta") or []

    async def fetch(self) -> SourceResult:
        headers = {"Accept": "application/json", "User-Agent": "aether-ai-orchestrator/2.0"}
        async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers=headers,
                                     transport=self.transport) as client:
            fetched = await asyncio.gather(
                *(self._fetch_board(client, filename) for filename in BOARD_FILES.values()))
        boards = {name: rows for name, (rows, _) in zip(BOARD_FILES, fetched, strict=True)}
        meta = {name: entries for name, (_, entries) in zip(BOARD_FILES, fetched, strict=True)}
        records = parse_leaderboard(boards, meta)
        if not records:
            raise ValueError("Local LLM Leaderboard tables contained no published scores")
        note = ("Public Harbor runs (DeepSWE, Terminal-Bench 2.1 and 4.1 subset, PLE) on quants/fine-tunes. "
                "No key needed. Multiple quant rows matching one model merge pessimistically (lowest score).")
        return SourceResult(records=records, tier="public", note=note)
