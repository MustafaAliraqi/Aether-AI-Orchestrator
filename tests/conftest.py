import os
import tempfile

# Keep the process-wide catalog (created when aether.api is imported) out of the repo.
os.environ.setdefault("AETHER_CATALOG_DB_PATH", os.path.join(tempfile.mkdtemp(), "models.sqlite3"))

import pytest  # noqa: E402

from aether.config import settings  # noqa: E402
from aether.providers.base import Generation, Provider  # noqa: E402
from aether.schemas import ModelProfile, ModelSource, TaskKind  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "planner_model", "")
    monkeypatch.setattr(settings, "retry_attempts", 2)


def make_model(mid, quality, cost=0.0, kind="coding", source=ModelSource.HOSTED, open_weights=True,
               basis="direct", halluc=None, tps=None, provider="fake", **extra):
    return ModelProfile(
        id=mid, provider=provider, model=mid, source=source, capabilities=[TaskKind(kind)],
        quality={kind: quality}, quality_basis={kind: basis}, open_weights=open_weights,
        input_cost_per_million=cost, output_cost_per_million=cost, hallucination_risk=halluc,
        tokens_per_second=tps, **extra)


class FakeProvider(Provider):
    """Scripted provider: replies maps model -> text | Exception | callable(prompt, system)."""
    name = "fake"

    def __init__(self, models=(), replies=None):
        self.models, self.replies, self.calls = list(models), replies or {}, []

    async def list_models(self):
        return self.models

    async def generate(self, model, prompt, system=None):
        self.calls.append((model, prompt, system))
        reply = self.replies.get(model, "ok result")
        if callable(reply):
            reply = await reply(prompt, system)
        if isinstance(reply, Exception):
            raise reply
        return Generation(reply, 10, 20)
