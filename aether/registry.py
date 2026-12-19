import asyncio
from aether.catalog import ModelCatalog
from aether.providers.base import Provider
class ProviderRegistry:
    def __init__(self, providers: list[Provider], catalog: ModelCatalog):
        self.providers, self.catalog = providers, catalog
    async def refresh(self):
        async def safe(provider):
            try: return await provider.list_models()
            except Exception: return []
        batches = await asyncio.gather(*(safe(p) for p in self.providers))
        found = [m for batch in batches for m in batch]
        for model in found: self.catalog.upsert(model)
        return found
