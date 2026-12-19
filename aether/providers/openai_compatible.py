import httpx
from aether.config import settings
from aether.providers.base import Provider
from aether.schemas import ModelProfile, ModelSource, TaskKind

class OpenAICompatibleProvider(Provider):
    """OpenRouter or any OpenAI-compatible /v1 endpoint."""
    name = "openai-compatible"
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = (base_url if base_url is not None else settings.openai_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.openai_api_key
    async def list_models(self) -> list[ModelProfile]:
        if not self.base_url: return []
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{self.base_url}/models", headers=headers)
            r.raise_for_status()
            data = r.json()
        return [ModelProfile(id=f"api:{m['id']}", provider=self.name, model=m["id"],
            source=ModelSource.HOSTED, capabilities=[TaskKind.GENERAL],
            tags=["provider-metadata-only"]) for m in data.get("data", []) if m.get("id")]
    async def generate(self, model: str, prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key: headers["Authorization"] = f"Bearer {self.api_key}"
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            r = await client.post(f"{self.base_url}/chat/completions", headers=headers,
                json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": .2})
            r.raise_for_status()
            return str(r.json()["choices"][0]["message"]["content"])
