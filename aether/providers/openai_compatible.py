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
            response = await client.get(f"{self.base_url}/models", headers=headers)
            response.raise_for_status()
            data = response.json()
        profiles = []
        for item in data.get("data", []):
            model_id = item.get("id")
            if not model_id: continue
            pricing = item.get("pricing") or {}
            try:
                prompt_cost = float(pricing["prompt"]) * 1_000_000
                completion_cost = float(pricing["completion"]) * 1_000_000
            except (KeyError, TypeError, ValueError):
                prompt_cost = completion_cost = None
            source = ModelSource.FREE_TIER if prompt_cost == 0 and completion_cost == 0 else ModelSource.HOSTED
            profiles.append(ModelProfile(id=f"api:{model_id}", provider=self.name, model=model_id,
                source=source, capabilities=[TaskKind.GENERAL],
                input_cost_per_million=prompt_cost, output_cost_per_million=completion_cost,
                context_window=item.get("context_length"), tags=["provider-metadata-only"]))
        return profiles
    async def generate(self, model: str, prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key: headers["Authorization"] = f"Bearer {self.api_key}"
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            response = await client.post(f"{self.base_url}/chat/completions", headers=headers,
                json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2})
            response.raise_for_status()
            return str(response.json()["choices"][0]["message"]["content"])
