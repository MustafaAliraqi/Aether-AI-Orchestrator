import json
import sqlite3
from pathlib import Path

from aether.config import settings
from aether.schemas import ModelProfile

_KEEP_IF_NONE = ("hallucination_risk", "tokens_per_second", "latency_s", "open_weights",
                 "license", "context_window")


def _evidence_key(item: dict) -> tuple:
    return (item.get("source"), item.get("benchmark"), item.get("task"))


class ModelCatalog:
    """SQLite-backed catalog. Provider refreshes never erase benchmark evidence."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or settings.catalog_db_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY, profile TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self._models: dict[str, ModelProfile] = {}
        with sqlite3.connect(self.db_path) as db:
            for model_id, raw in db.execute("SELECT id, profile FROM models"):
                self._models[model_id] = ModelProfile.model_validate_json(raw)

    @staticmethod
    def merge(old: ModelProfile, new: ModelProfile) -> ModelProfile:
        data = new.model_dump()
        for key in ("quality", "quality_basis", "metrics"):
            data[key] = {**getattr(old, key), **getattr(new, key)}
        for key in _KEEP_IF_NONE:
            if data[key] is None:
                data[key] = getattr(old, key)
        evidence = {_evidence_key(e): e for e in old.evidence}
        evidence.update({_evidence_key(e): e for e in new.evidence})
        data["evidence"] = list(evidence.values())
        data["aliases"] = sorted({*old.aliases, *new.aliases})
        data["tags"] = sorted({*old.tags, *new.tags})
        new_priced = new.input_cost_per_million is not None and new.output_cost_per_million is not None
        old_priced = old.input_cost_per_million is not None and old.output_cost_per_million is not None
        keep_old_price = old_priced and (
            not new_priced or (new.price_source == "reference" and old.price_source != "reference"))
        if keep_old_price:
            data["input_cost_per_million"] = old.input_cost_per_million
            data["output_cost_per_million"] = old.output_cost_per_million
            data["price_source"] = old.price_source
        return ModelProfile(**data)

    def upsert(self, profile: ModelProfile, replace_sources: tuple[str, ...] = ()) -> ModelProfile:
        previous = self._models.get(profile.id)
        if previous:
            if replace_sources:  # a refreshed source supersedes its own older evidence
                previous = previous.model_copy(update={"evidence": [
                    e for e in previous.evidence if e.get("source") not in replace_sources]})
            profile = self.merge(previous, profile)
        self._models[profile.id] = profile
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO models(id, profile) VALUES(?, ?) "
                       "ON CONFLICT(id) DO UPDATE SET profile=excluded.profile",
                       (profile.id, profile.model_dump_json()))
        return profile

    def remove_source(self, source_name: str, metric_prefix: str) -> int:
        """Purge a retired source's evidence, metrics and cached metadata, recomputing quality."""
        from aether.taxonomy import derive_task_quality

        removed = 0
        with sqlite3.connect(self.db_path) as db:
            for key in (f"status:{source_name}", f"cache:{source_name}"):
                db.execute("DELETE FROM meta WHERE key=?", (key,))
            for model_id, profile in list(self._models.items()):
                metrics = {k: v for k, v in profile.metrics.items() if not k.startswith(metric_prefix)}
                evidence = [e for e in profile.evidence if e.get("source") != source_name]
                if metrics == profile.metrics and evidence == profile.evidence:
                    continue
                quality, basis, _ = derive_task_quality(metrics, settings.allow_proxy_evidence)
                updated = profile.model_copy(update={
                    "metrics": metrics, "evidence": evidence, "quality": quality, "quality_basis": basis})
                self._models[model_id] = updated
                db.execute("UPDATE models SET profile=? WHERE id=?",
                           (updated.model_dump_json(), model_id))
                removed += 1
        return removed

    def all(self) -> list[ModelProfile]:
        return list(self._models.values())

    def get(self, model_id: str) -> ModelProfile | None:
        return self._models.get(model_id)

    def set_meta(self, key: str, value) -> None:
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO meta(key, value) VALUES(?, ?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    def get_meta(self, key: str, default=None):
        with sqlite3.connect(self.db_path) as db:
            row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default


_default: ModelCatalog | None = None


def default_catalog() -> ModelCatalog:
    """Process-wide catalog, created on first use (no side effects at import time)."""
    global _default
    if _default is None:
        _default = ModelCatalog()
    return _default
