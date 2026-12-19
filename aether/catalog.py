from aether.schemas import ModelProfile

class ModelCatalog:
    """In-memory catalog that preserves benchmark evidence during provider refreshes."""
    def __init__(self):
        self._models: dict[str, ModelProfile] = {}

    def upsert(self, profile: ModelProfile):
        previous = self._models.get(profile.id)
        if previous:
            data = profile.model_dump()
            # Provider discovery must never erase independently measured evidence.
            for key in ("quality", "hallucination_risk", "input_cost_per_million",
                        "output_cost_per_million", "tokens_per_second", "latency_s",
                        "context_window", "license", "evidence"):
                incoming = data.get(key)
                old = getattr(previous, key)
                if incoming in (None, {}, []) and old not in (None, {}, []):
                    data[key] = old
            profile = ModelProfile(**data)
        self._models[profile.id] = profile

    def all(self):
        return list(self._models.values())

    def get(self, model_id: str):
        return self._models.get(model_id)

catalog = ModelCatalog()
