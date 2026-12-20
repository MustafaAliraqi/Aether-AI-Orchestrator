from aether.catalog import ModelCatalog
from aether.schemas import ModelProfile, ModelSource, TaskKind


def test_catalog_persists_and_preserves_evidence(tmp_path):
    path = str(tmp_path / "models.sqlite3")
    catalog = ModelCatalog(path)
    measured = ModelProfile(id="local:test", provider="ollama", model="test",
        source=ModelSource.LOCAL, capabilities=[TaskKind.CODING],
        quality={"coding": .82}, hallucination_risk=.12,
        evidence=[{"source": "local-eval", "samples": 50}])
    catalog.upsert(measured)
    # A provider refresh has no benchmark fields and must not erase measured values.
    discovered = ModelProfile(id="local:test", provider="ollama", model="test",
        source=ModelSource.LOCAL, capabilities=[TaskKind.GENERAL])
    catalog.upsert(discovered)
    reloaded = ModelCatalog(path).get("local:test")
    assert reloaded is not None
    assert reloaded.quality["coding"] == .82
    assert reloaded.hallucination_risk == .12
