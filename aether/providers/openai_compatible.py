import httpx

from aether.config import settings
from aether.providers.base import Generation, Provider
from aether.schemas import ModelProfile, ModelSource, TaskKind


class OpenAICompatibleProvider(Provider):
    """OpenRouter or any OpenAI-compatible /v1 endpoint."""
    name = "openai-compatible"

    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = (base_url if base_url is not None else settings.openai_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.openai_api_key

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def list_models(self) -> list[ModelProfile]:
        if not self.base_url:
            return []
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(f"{self.base_url}/models", headers=self._headers())
            response.raise_for_status()
            data = response.json()
        wanted = set(settings.configured_openai_models)
        profiles = []
        for item in data.get("data", []):
            model_id = item.get("id")
            if not model_id or (wanted and model_id not in wanted):
                continue
            pricing = item.get("pricing") or {}
            try:
                prompt_cost = float(pricing["prompt"]) * 1_000_000
                completion_cost = float(pricing["completion"]) * 1_000_000
            except (KeyError, TypeError, ValueError):
                prompt_cost = completion_cost = None
            free = prompt_cost == 0 and completion_cost == 0
            aliases = [model_id]
            if item.get("hugging_face_id"):
                aliases.append(str(item["hugging_face_id"]))
            profiles.append(ModelProfile(
                id=f"api:{model_id}", provider=self.name, model=model_id,
                source=ModelSource.FREE_TIER if free else ModelSource.HOSTED,
                capabilities=[TaskKind.GENERAL], aliases=aliases,
                input_cost_per_million=prompt_cost, output_cost_per_million=completion_cost,
                price_source="provider" if prompt_cost is not None else None,
                context_window=item.get("context_length"), tags=["provider-metadata-only"]))
        return profiles

    async def generate(self, model: str, prompt: str, system: str | None = None) -> Generation:
        messages = ([{"role": "system", "content": system}] if system else [])
        messages.append({"role": "user", "content": prompt})
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            response = await client.post(f"{self.base_url}/chat/completions", headers=self._headers(),
                                         json={"model": model, "messages": messages, "temperature": 0.2})
            response.raise_for_status()
            data = response.json()
        usage = data.get("usage") or {}
        return Generation(str(data["choices"][0]["message"]["content"] or ""),
                          usage.get("prompt_tokens"), usage.get("completion_tokens"))
