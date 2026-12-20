import csv
import io
import zipfile
from datetime import UTC, datetime

import httpx

from aether.sources.base import BenchmarkSource, SourceRecord, SourceResult, normalize

_FILES = ("epoch_capabilities_index.csv", "eci_scores.csv")


def _pick(row: dict[str, str], *names: str) -> str:
    for name in names:
        if row.get(name):
            return row[name].strip()
    return ""


def parse_zip(content: bytes, observed_at: str) -> list[SourceRecord]:
    """Read the Epoch Capabilities Index table from Epoch's benchmark_data.zip."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        members = {name.lower().rsplit("/", 1)[-1]: name for name in archive.namelist()}
        member = next((members[f] for f in _FILES if f in members), None)
        if member is None:
            raise ValueError("benchmark_data.zip has no ECI table (epoch_capabilities_index.csv)")
        text = io.TextIOWrapper(archive.open(member), encoding="utf-8-sig", newline="")
        rows = [{(k or "").strip().lower(): (v or "") for k, v in row.items()}
                for row in csv.DictReader(text)]
    records = []
    for row in rows:
        version = _pick(row, "model version", "model_version", "model")
        try:
            score = float(_pick(row, "eci score", "eci", "eci_score"))
        except ValueError:
            continue
        display = _pick(row, "display name", "model name", "model_name") or version
        access = _pick(row, "model accessibility", "accessibility").lower()
        open_weights = None
        if access:
            if "open" in access and "closed" not in access:
                open_weights = True
            elif any(k in access for k in ("api", "closed", "hosted", "proprietary", "unreleased")):
                open_weights = False
        records.append(SourceRecord(
            source="epoch", name=display, aliases=[a for a in {version, _pick(row, "model name")} if a],
            creator=_pick(row, "organization") or None, observed_at=observed_at,
            raw={"epoch:eci": score}, open_weights=open_weights,
            license=_pick(row, "model accessibility", "accessibility") or None))
    if not records:
        raise ValueError("ECI table contained no usable rows")
    normalize(records)
    return records


class EpochSource(BenchmarkSource):
    name = "epoch"
    label = "Epoch AI"
    url = "https://epoch.ai/benchmarks"
    attribution = "Data: Epoch AI, 'Capabilities & benchmarking' (epoch.ai), CC BY 4.0"
    license_note = ("Free, no key. CC BY 4.0: credit Epoch AI. External benchmark data inside the "
                    "hub keeps its original license. Provides the Epoch Capabilities Index and "
                    "model accessibility (open weights vs API); no pricing or hallucination data.")

    def __init__(self, url: str, transport=None):
        self.zip_url, self.transport = url, transport

    async def fetch(self) -> SourceResult:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True, transport=self.transport) as client:
            response = await client.get(self.zip_url)
            response.raise_for_status()
        observed = datetime.now(UTC).date().isoformat()
        return SourceResult(records=parse_zip(response.content, observed), tier="public",
                            note="ECI only; Epoch's per-benchmark files are not parsed yet.")
