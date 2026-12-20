from aether.catalog import ModelCatalog
from aether.intelligence import apply_records, reapply_cached, refresh_sources, source_statuses
from aether.schemas import ModelProfile, ModelSource, TaskKind
from aether.sources import BenchmarkSource, SourceRecord, SourceResult
from aether.sources.base import normalize
from aether.taxonomy import derive_task_quality


def records(*specs):
    out = [SourceRecord(source="artificial_analysis", name=n, aliases=a, raw=raw, observed_at="2026-12-19",
                        hallucination_risk=h, open_weights=ow, tokens_per_second=tps,
                        input_cost_per_million=1.0, output_cost_per_million=3.0)
           for n, a, raw, h, ow, tps in specs]
    normalize(out)
    return out


def test_proxy_is_flagged_and_direct_wins():
    q, basis, _ = derive_task_quality({"aa:intelligence_index": 0.8})
    assert basis["coding"] == "proxy" and q["coding"] == 0.8 and basis["general"] == "direct"
    q, basis, used = derive_task_quality({"aa:intelligence_index": 0.8, "aa:scicode": 0.5})
    assert basis["coding"] == "direct" and q["coding"] == 0.5 and used["coding"] == ["aa:scicode"]
    assert derive_task_quality({"aa:intelligence_index": 0.8}, allow_proxy=False)[0].get("coding") is None


def test_apply_joins_models_and_keeps_provider_price(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:z-ai/glm", provider="p", model="z-ai/glm", aliases=["z-ai/glm"],
                                input_cost_per_million=0.5, output_cost_per_million=1.0,
                                price_source="provider"))
    catalog.upsert(ModelProfile(id="ollama:tiny:1b", provider="ollama", model="tiny:1b",
                                source=ModelSource.LOCAL, open_weights=True))
    catalog.upsert(ModelProfile(id="api:unknown", provider="p", model="unknown"))
    recs = records(("GLM", ["z-ai/glm"], {"aa:intelligence_index": 40.0, "aa:scicode": 0.6}, 0.39, True, 70.0),
                   ("Other", [], {"aa:intelligence_index": 10.0, "aa:scicode": 0.1}, None, None, None))
    stats = apply_records(catalog, "artificial_analysis", "https://aa", recs)
    glm = catalog.get("api:z-ai/glm")
    assert stats["matched_models"] == 1
    assert glm.quality["coding"] == 1.0 and glm.quality_basis["coding"] == "direct"
    assert glm.hallucination_risk == 0.39 and glm.tokens_per_second == 70.0 and glm.open_weights is True
    assert glm.input_cost_per_million == 0.5 and glm.price_source == "provider"  # not overwritten
    assert all({"source", "benchmark", "observed_at", "task"} <= set(e) for e in glm.evidence)
    assert catalog.get("api:unknown").quality == {}  # unmatched stays unrated


def test_reference_price_fills_unpriced_hosted_only(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:glm", provider="p", model="glm", aliases=["glm"]))
    catalog.upsert(ModelProfile(id="ollama:glm", provider="ollama", model="glm", source=ModelSource.LOCAL))
    recs = records(("GLM", ["glm"], {"aa:intelligence_index": 40.0}, None, None, None))
    apply_records(catalog, "artificial_analysis", "https://aa", recs)
    assert catalog.get("api:glm").price_source == "reference"
    assert catalog.get("ollama:glm").input_cost_per_million is None


def test_second_refresh_replaces_own_evidence_and_provider_refresh_keeps_it(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))
    first = records(("M", ["m"], {"aa:intelligence_index": 40.0}, None, None, None))
    apply_records(catalog, "artificial_analysis", "u", first)
    second = records(("M", ["m"], {"aa:intelligence_index": 41.0, "aa:scicode": 0.5}, None, None, None))
    apply_records(catalog, "artificial_analysis", "u", second)
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))  # provider refresh
    model = catalog.get("api:m")
    assert len([e for e in model.evidence if e["benchmark"] == "aa:scicode"]) == 1
    assert model.quality["coding"] == 0.5 or model.quality["coding"] == 1.0
    assert model.metrics  # not erased


class StubSource(BenchmarkSource):
    name, label, url, attribution, license_note = "epoch", "Epoch AI", "https://e", "a", "l"

    def __init__(self, fail=False):
        self.fail, self.calls = fail, 0

    async def fetch(self):
        self.calls += 1
        if self.fail:
            raise RuntimeError("network down")
        rec = SourceRecord(source="epoch", name="M", aliases=["m"], raw={"epoch:eci": 100.0},
                           observed_at="2026-12-19")
        normalize([rec])
        return SourceResult(records=[rec], tier="public")


async def test_refresh_respects_ttl_keeps_cache_on_failure_and_reapplies(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))
    ok = StubSource()
    statuses = await refresh_sources(catalog, [ok])
    assert ok.calls == 1 and catalog.get("api:m").quality["general"] == 0.5
    await refresh_sources(catalog, [ok])
    assert ok.calls == 1  # fresh: no second fetch
    bad = StubSource(fail=True)
    statuses = await refresh_sources(catalog, [bad], force=True)
    epoch = next(s for s in statuses if s["source"] == "epoch")
    assert epoch["ok"] is False and "network down" in epoch["error"]
    assert catalog.get("api:m").quality["general"] == 0.5  # previous data still used
    catalog.upsert(ModelProfile(id="api:new", provider="p", model="new", aliases=["m"]))
    reapply_cached(catalog, [bad])
    assert catalog.get("api:new").quality["general"] == 0.5
    assert {s["source"] for s in source_statuses(catalog, [bad])} == {"artificial_analysis", "epoch"}
    assert TaskKind.CODING.value in catalog.get("api:m").quality
