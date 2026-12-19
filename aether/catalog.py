import sqlite3
from pathlib import Path
from aether.config import settings
from aether.schemas import ModelProfile

class ModelCatalog:
    """SQLite-backed model catalog preserving benchmark evidence across refreshes."""
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or settings.catalog_db_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY, profile TEXT NOT NULL)")
        self._models: dict[str, ModelProfile] = {}
        with sqlite3.connect(self.db_path) as db:
            for model_id, raw in db.execute("SELECT id, profile FROM models"):
                self._models[model_id] = ModelProfile.model_validate_json(raw)

    def upsert(self, profile: ModelProfile):
        previous = self._models.get(profile.id)
        if previous:
            data = profile.model_dump()
            for key in ("quality", "hallucination_risk", "input_cost_per_million",
                        "output_cost_per_million", "tokens_per_second", "latency_s",
                        "context_window", "license", "evidence"):
                incoming, old = data.get(key), getattr(previous, key)
                if incoming in (None, {}, []) and old not in (None, {}, []):
                    data[key] = old
            profile = ModelProfile(**data)
        self._models[profile.id] = profile
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO models(id, profile) VALUES(?, ?) "
                       "ON CONFLICT(id) DO UPDATE SET profile=excluded.profile",
                       (profile.id, profile.model_dump_json()))

    def all(self):
        return list(self._models.values())

    def get(self, model_id: str):
        return self._models.get(model_id)

catalog = ModelCatalog()
