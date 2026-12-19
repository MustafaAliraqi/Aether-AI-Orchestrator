import httpx
from aether.config import settings
from aether.providers.base import Provider
from aether.schemas import ModelProfile, ModelSource, TaskKind

class OllamaProvider(Provider):
    name = "ollama"
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.ollama_url).rstrip("/")
    async def list_models(self) -> list[ModelProfile]:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{self.base_url}/api/tags")
            r.raise_for_status()
            data = r.json()
        return [ModelProfile(id=f"ollama:{m['name']}", provider=self.name,
            model=m["name"], source=ModelSource.LOCAL, capabilities=list(TaskKind), tags=["local"])
            for m in data.get("models", [])]
    async def generate(self, model: str, prompt: str) -> str:
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            r = await client.post(f"{self.base_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False})
            r.raise_for_status()
            return str(r.json().get("response", ""))
