from aether.catalog import ModelCatalog
from aether.config import settings
from aether.intelligence import (
    apply_records,
    purge_retired_sources,
    reapply_cached,
    refresh_sources,
    source_statuses,
)
from aether.schemas import ModelProfile, ModelSource, TaskKind
from aether.sources import BenchmarkSource, SourceRecord, SourceResult
from aether.sources.base import normalize
from aether.taxonomy import derive_task_quality

SOURCE = "local_llm_leaderboard"


def records(*specs):
    out = [SourceRecord(source=SOURCE, name=n, aliases=a, raw=raw, observed_at="2026-12-19",
                        hallucination_risk=h, open_weights=ow, tokens_per_second=tps,
                        input_cost_per_million=1.0, output_cost_per_million=3.0)
           for n, a, raw, h, ow, tps in specs]
    normalize(out)
    return out


def test_proxy_is_flagged_and_direct_wins():
    q, basis, _ = derive_task_quality({"llb:tb21": 0.8})
    assert basis["coding"] == "direct" and q["coding"] == 0.8
    assert basis["research"] == "proxy" and q["research"] == 0.8 and basis["general"] == "direct"

    q, basis, used = derive_task_quality({"llb:tb21": 0.8, "llb:ple": 0.4})
    assert basis["reasoning"] == "direct" and q["reasoning"] == 0.4 and used["reasoning"] == ["llb:ple"]

    q, basis, _ = derive_task_quality({"epoch:eci": 0.7})
    assert basis["coding"] == "proxy" and q["coding"] == 0.7
    assert derive_task_quality({"epoch:eci": 0.7}, allow_proxy=False)[0].get("coding") is None


def test_apply_joins_models_and_keeps_provider_price(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:qwen", provider="p", model="qwen4:35b-a3b",
                                aliases=["Qwen4-35B-A3B"],
                                input_cost_per_million=0.5, output_cost_per_million=1.0,
                                price_source="provider"))
    catalog.upsert(ModelProfile(id="ollama:tiny:1b", provider="ollama", model="tiny:1b",
                                source=ModelSource.LOCAL, open_weights=True))
    catalog.upsert(ModelProfile(id="api:unknown", provider="p", model="unknown"))
    recs = records(("Qwen4 Q4_K_M", ["Qwen4-35B-A3B"], {"llb:deepswe": 60.0, "llb:tb21": 70.0},
                    None, True, None),
                   ("Other", [], {"llb:deepswe": 20.0, "llb:tb21": 10.0}, None, None, None))
    stats = apply_records(catalog, SOURCE, "https://leaderboard", recs)
    qwen = catalog.get("api:qwen")
    assert stats["matched_models"] == 1
    assert qwen.quality["coding"] == 1.0 and qwen.quality_basis["coding"] == "direct"
    assert qwen.open_weights is True and qwen.input_cost_per_million == 0.5
    assert qwen.price_source == "provider"  # not overwritten
    assert all({"source", "benchmark", "observed_at", "task"} <= set(e) for e in qwen.evidence)
    assert catalog.get("api:unknown").quality == {}  # unmatched stays unrated


def test_reference_price_fills_unpriced_hosted_only(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:glm", provider="p", model="glm", aliases=["glm"]))
    catalog.upsert(ModelProfile(id="ollama:glm", provider="ollama", model="glm", source=ModelSource.LOCAL))
    recs = records(("GLM", ["glm"], {"llb:deepswe": 40.0}, None, None, None))
    apply_records(catalog, SOURCE, "https://leaderboard", recs)
    assert catalog.get("api:glm").price_source == "reference"
    assert catalog.get("ollama:glm").input_cost_per_million is None


def test_second_refresh_replaces_own_evidence_and_provider_refresh_keeps_it(tmp_path):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))
    first = records(("M", ["m"], {"llb:deepswe": 40.0}, None, None, None))
    apply_records(catalog, SOURCE, "u", first)
    second = records(("M", ["m"], {"llb:deepswe": 41.0, "llb:tb21": 0.5}, None, None, None))
    apply_records(catalog, SOURCE, "u", second)
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))  # provider refresh
    model = catalog.get("api:m")
    assert len([e for e in model.evidence if e["benchmark"] == "llb:tb21"]) == 1
    assert model.quality["coding"] in (0.5, 1.0)
    assert model.metrics  # not erased


def test_purge_retired_sources_removes_aa_evidence_metrics_and_meta(tmp_path):
    db = str(tmp_path / "c.sqlite3")
    catalog = ModelCatalog(db)
    catalog.upsert(ModelProfile(
        id="m", provider="p", model="m",
        metrics={"aa:scicode": 0.9, "epoch:eci": 0.6}, quality={"coding": 0.9}, quality_basis={"coding": "direct"},
        evidence=[{"source": "artificial_analysis", "benchmark": "aa:scicode", "task": "coding",
                   "observed_at": "2026-01-01"},
                  {"source": "epoch", "benchmark": "epoch:eci", "task": "general",
                   "observed_at": "2026-01-01"}]))
    catalog.set_meta("cache:artificial_analysis", [{"name": "m"}])
    catalog.set_meta("status:artificial_analysis", {"ok": True})

    purge_retired_sources(catalog)
    # Second call is a no-op guarded by the migration flag.
    assert catalog.get_meta("migration:retired_sources_v1") is True
    m = ModelCatalog(db).get("m")
    assert "aa:scicode" not in m.metrics and m.metrics["epoch:eci"] == 0.6
    assert all(e["source"] != "artificial_analysis" for e in m.evidence)
    assert "aa:scicode" not in m.quality and m.quality.get("general") == 0.6
    assert catalog.get_meta("cache:artificial_analysis") is None
    assert catalog.get_meta("status:artificial_analysis") is None

    # Profiles with ONLY AA data lose their stale quality scores too.
    catalog2 = ModelCatalog(str(tmp_path / "c2.sqlite3"))
    catalog2.upsert(ModelProfile(
        id="x", provider="p", model="x", metrics={"aa:intelligence_index": 1.0},
        quality={"coding": 1.0}, quality_basis={"coding": "proxy"}))
    catalog2.remove_source("artificial_analysis", "aa:")
    x = catalog2.get("x")
    assert x.metrics == {} and x.quality == {} and x.quality_basis == {}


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


async def test_refresh_respects_ttl_keeps_cache_on_failure_and_reapplies(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "allow_proxy_evidence", True)
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    catalog.upsert(ModelProfile(id="api:m", provider="p", model="m", aliases=["m"]))
    ok = StubSource()
    await refresh_sources(catalog, [ok])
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
    assert {s["source"] for s in source_statuses(catalog, [bad])} == {"local_llm_leaderboard", "epoch"}
    assert TaskKind.CODING.value in catalog.get("api:m").quality


def test_default_sources_need_no_benchmark_api_key():
    from aether.intelligence import build_sources

    built = build_sources()
    names = [s.name for s in built]
    assert "local_llm_leaderboard" in names and "artificial_analysis" not in names
