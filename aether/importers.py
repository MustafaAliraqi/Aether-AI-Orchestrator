import json
from pathlib import Path
from aether.catalog import ModelCatalog
from aether.schemas import ModelProfile

def import_profiles(path: str, catalog: ModelCatalog) -> int:
    """Import normalized benchmark-backed profiles from a JSON file."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    records = payload.get("models", payload) if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise ValueError("Expected a JSON array or an object with a models array")
    imported = 0
    for record in records:
        profile = ModelProfile.model_validate(record)
        if not profile.evidence:
            raise ValueError(f"{profile.id}: evidence provenance is required")
        catalog.upsert(profile)
        imported += 1
    return imported
