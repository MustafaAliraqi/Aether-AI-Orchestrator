"""Fetch benchmark/pricing data, join it to the models you can actually run, derive per-task quality."""
import logging
from datetime import UTC, datetime

from aether.catalog import ModelCatalog
from aether.config import settings
from aether.matching import RecordIndex
from aether.sources import BenchmarkSource, EpochSource, LocalLLMLeaderboardSource, SourceRecord
from aether.taxonomy import derive_task_quality

log = logging.getLogger("aether.intelligence")


def build_sources() -> list[BenchmarkSource]:
    sources: list[BenchmarkSource] = []
    if settings.leaderboard_enabled:
        sources.append(LocalLLMLeaderboardSource(settings.leaderboard_base_url))
    if settings.epoch_enabled:
        sources.append(EpochSource(settings.epoch_url))
    return sources


def purge_retired_sources(catalog: ModelCatalog) -> None:
    """One-time migration: drop legacy Artificial Analysis data from existing SQLite catalogs."""
    if catalog.get_meta("migration:retired_sources_v1"):
        return
    removed = catalog.remove_source("artificial_analysis", "aa:")
    catalog.set_meta("migration:retired_sources_v1", True)
    if removed:
        log.info("removed legacy Artificial Analysis evidence from %d profiles", removed)


def apply_records(catalog: ModelCatalog, source: str, url: str, records: list[SourceRecord]) -> dict:
    """Write matched benchmark data into catalog profiles. Unmatched models stay unrated."""
    index = RecordIndex(records)
    matched = ambiguous = 0
    for profile in catalog.all():
        recs, how = index.match([profile.model, *profile.aliases])
        if not recs:
            continue
        matched += 1
        ambiguous += len(recs) > 1
        keys = {k for r in recs for k in r.metrics}
        new_metrics = {k: min(r.metrics[k] for r in recs if k in r.metrics) for k in keys}
        all_metrics = {**profile.metrics, **new_metrics}
        quality, basis, used = derive_task_quality(all_metrics, settings.allow_proxy_evidence)
        evidence = []
        for metric in sorted(new_metrics):
            kinds = [k for k, ms in used.items() if metric in ms]
            if not kinds:
                continue
            evidence.append({
                "source": source, "benchmark": metric, "task": ",".join(kinds),
                "observed_at": recs[0].observed_at, "source_url": url,
                "score_raw": min(r.raw[metric] for r in recs if metric in r.raw),
                "score_norm": round(new_metrics[metric], 4), "matched_name": recs[0].name,
                "match": how + (f", ambiguous x{len(recs)} (lowest score used)" if len(recs) > 1 else "")})
        patch = profile.model_copy(deep=True)
        patch.metrics, patch.quality, patch.quality_basis = new_metrics, quality, basis
        patch.evidence = evidence
        risks = [r.hallucination_risk for r in recs if r.hallucination_risk is not None]
        if risks:
            patch.hallucination_risk = max(risks)
        speeds = [r.tokens_per_second for r in recs if r.tokens_per_second]
        if speeds:
            patch.tokens_per_second = min(speeds)
        flags = {r.open_weights for r in recs if r.open_weights is not None}
        if len(flags) == 1 and patch.open_weights is None:
            patch.open_weights = flags.pop()
        licenses = [r.license for r in recs if r.license]
        if licenses and not patch.license:
            patch.license = licenses[0]
        priced = [r for r in recs if r.input_cost_per_million is not None
                  and r.output_cost_per_million is not None]
        if priced and patch.input_cost_per_million is None and patch.source.value != "local":
            patch.input_cost_per_million = max(r.input_cost_per_million for r in priced)
            patch.output_cost_per_million = max(r.output_cost_per_million for r in priced)
            patch.price_source = "reference"
        catalog.upsert(patch, replace_sources=(source,))
    return {"matched_models": matched, "ambiguous_matches": ambiguous}


def _store(catalog: ModelCatalog, source: BenchmarkSource, records, tier, note, error=None) -> dict:
    status = catalog.get_meta(f"status:{source.name}", {})
    if error is None:
        stats = apply_records(catalog, source.name, source.url, records)
        status = {"ok": True, "records": len(records), "tier": tier, "note": note, "error": None,
                  "fetched_at": datetime.now(UTC).isoformat(), **stats}
    else:
        status = {**status, "ok": False, "error": error}
    status.update(source=source.name, label=source.label, url=source.url,
                  attribution=source.attribution, license_note=source.license_note, configured=True)
    catalog.set_meta(f"status:{source.name}", status)
    return status


def _age_hours(status: dict) -> float | None:
    if not status.get("fetched_at"):
        return None
    return (datetime.now(UTC) - datetime.fromisoformat(status["fetched_at"])).total_seconds() / 3600


async def refresh_sources(catalog: ModelCatalog, sources: list[BenchmarkSource], force: bool = False):
    """Refresh stale sources (or all with force). Failures keep previously cached data in use."""
    purge_retired_sources(catalog)
    for source in sources:
        status = catalog.get_meta(f"status:{source.name}", {})
        age = _age_hours(status)
        if not force and status.get("ok") and age is not None and age < settings.source_ttl_hours:
            continue
        try:
            result = await source.fetch()
            catalog.set_meta(f"cache:{source.name}",
                             [r.model_dump() for r in result.records])
            _store(catalog, source, result.records, result.tier, result.note)
        except Exception as exc:  # noqa: BLE001 - one failing source must not stop the others
            log.warning("source %s failed: %s", source.name, exc)
            _store(catalog, source, [], None, None, error=f"{type(exc).__name__}: {exc}")
    return source_statuses(catalog, sources)


def reapply_cached(catalog: ModelCatalog, sources: list[BenchmarkSource]) -> None:
    """Join cached source data to models discovered since the last fetch (no network)."""
    purge_retired_sources(catalog)
    for source in sources:
        cached = catalog.get_meta(f"cache:{source.name}")
        if cached:
            apply_records(catalog, source.name, source.url, [SourceRecord(**r) for r in cached])


def source_statuses(catalog: ModelCatalog, sources: list[BenchmarkSource]) -> list[dict]:
    configured = {s.name: s for s in sources}
    out = []
    for cls in (LocalLLMLeaderboardSource, EpochSource):
        status = catalog.get_meta(f"status:{cls.name}", {})
        source = configured.get(cls.name)
        status = {"source": cls.name, "label": cls.label, "url": cls.url,
                  "attribution": cls.attribution, "license_note": cls.license_note,
                  "configured": source is not None, "ok": None, **status}
        status["configured"] = source is not None
        age = _age_hours(status)
        status["age_hours"] = None if age is None else round(age, 1)
        out.append(status)
    return out
