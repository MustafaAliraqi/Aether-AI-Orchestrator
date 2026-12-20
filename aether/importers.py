import json
from pathlib import Path

from aether.benchmarks import validate_evidence
from aether.catalog import ModelCatalog
from aether.schemas import ModelProfile


def import_profiles(path: str, catalog: ModelCatalog) -> int:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    records = payload.get("models", payload) if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise ValueError("Expected a JSON array or an object with a models array")  # noqa: TRY004 - malformed input, not a type bug
    profiles = [ModelProfile.model_validate(record) for record in records]
    for profile in profiles:
        validate_evidence(profile)
    for profile in profiles:
        catalog.upsert(profile)
    return len(profiles)
