from aether.schemas import ModelProfile

class ModelCatalog:
    """In-memory catalog; benchmark evidence is explicit, never fabricated."""
    def __init__(self): self._models: dict[str,ModelProfile] = {}
    def upsert(self, profile: ModelProfile): self._models[profile.id] = profile
    def all(self): return list(self._models.values())
    def get(self, model_id: str): return self._models.get(model_id)

catalog = ModelCatalog()
