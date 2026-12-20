from datetime import UTC, datetime

import httpx

from aether.sources.base import BenchmarkSource, SourceRecord, SourceResult, normalize

BASE = "https://artificialanalysis.ai"
PATHS = {"pro": "/api/v2/language/models", "free": "/api/v2/language/models/free"}
_SKIP = ("elo", "refusal", "personality")


class ForbiddenTier(Exception):
    pass


def _num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def parse_models(items: list[dict], observed_at: str) -> list[SourceRecord]:
    """Parse Free- or Pro-shaped /api/v2/language/models items. Nulls stay unknown."""
    records = []
    for item in items:
        raw: dict[str, float] = {}
        for key, value in (item.get("evaluations") or {}).items():
            number = _num(value)
            if number is not None and not any(s in key for s in _SKIP):
                raw["aa:" + key.removeprefix("artificial_analysis_")] = number
        pricing = item.get("pricing") or {}
        perf = item.get("performance_v3") or {}
        legacy = item.get("performance") or {}
        non_hallucination = _num((item.get("evaluations") or {}).get("aa_omniscience_non_hallucination_rate"))
        aliases = [a for a in (item.get("slug"), item.get("openrouter_api_id")) if a]
        hf = item.get("huggingface_url")
        if hf and "huggingface.co/" in hf:
            aliases.append(hf.split("huggingface.co/", 1)[1].strip("/"))
        open_weights = (item.get("licensing") or {}).get("is_open_weights")
        records.append(SourceRecord(
            source="artificial_analysis", name=str(item.get("name") or item.get("slug") or ""),
            aliases=aliases, creator=(item.get("model_creator") or {}).get("name"),
            observed_at=observed_at, raw=raw,
            input_cost_per_million=_num(pricing.get("price_1m_input_tokens")),
            output_cost_per_million=_num(pricing.get("price_1m_output_tokens")),
            tokens_per_second=_num(perf.get("mean_output_tokens_per_second"))
            or _num(legacy.get("median_output_tokens_per_second")),
            time_to_first_token_s=_num(perf.get("mean_time_to_first_token_seconds")),
            hallucination_risk=None if non_hallucination is None else round(1 - non_hallucination, 4),
            open_weights=open_weights if isinstance(open_weights, bool) else None,
            context_window=item.get("context_window_tokens")))
    normalize(records)
    return records


class ArtificialAnalysisSource(BenchmarkSource):
    name = "artificial_analysis"
    label = "Artificial Analysis"
    url = "https://artificialanalysis.ai/"
    attribution = "Data: Artificial Analysis (artificialanalysis.ai)"
    license_note = ("API use requires attribution. Free keys are for internal use only (no "
                    "redistribution); 100 requests/day. Pro adds per-benchmark scores, "
                    "hallucination rate and open-weights flags.")

    def __init__(self, api_key: str, endpoint: str = "auto", base_url: str = BASE, transport=None):
        self.api_key, self.endpoint, self.base_url, self.transport = api_key, endpoint, base_url, transport

    async def _all_pages(self, client: httpx.AsyncClient, path: str) -> list[dict]:
        items: list[dict] = []
        for page in range(1, 11):
            response = await client.get(self.base_url + path, params={"page": page})
            if response.status_code == 403:
                raise ForbiddenTier(path)
            if response.status_code == 401:
                raise PermissionError("Artificial Analysis rejected the API key (401)")
            if response.status_code == 429:
                raise RuntimeError("Artificial Analysis daily rate limit reached; retry after "
                                   f"{response.headers.get('Retry-After', '?')}s")
            response.raise_for_status()
            payload = response.json()
            items.extend(payload.get("data") or [])
            if not (payload.get("pagination") or {}).get("has_more"):
                break
        return items

    async def fetch(self) -> SourceResult:
        if not self.api_key:
            raise PermissionError("No Artificial Analysis API key configured (AETHER_AA_API_KEY)")
        tiers = ["pro", "free"] if self.endpoint == "auto" else [self.endpoint]
        headers = {"x-api-key": self.api_key, "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=30, headers=headers, transport=self.transport) as client:
            for tier in tiers:
                try:
                    items = await self._all_pages(client, PATHS[tier])
                except ForbiddenTier:
                    continue
                observed = datetime.now(UTC).date().isoformat()
                note = None if tier == "pro" else (
                    "Free tier: headline indices, price and speed only. No per-benchmark scores, "
                    "hallucination rate or open-weights flag, so task evidence is proxy-based.")
                return SourceResult(records=parse_models(items, observed), tier=tier, note=note)
        raise PermissionError("API key has no access to the language models endpoints (403)")
