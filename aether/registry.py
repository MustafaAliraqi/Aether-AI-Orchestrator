import asyncio
import logging

from aether.catalog import ModelCatalog
from aether.intelligence import reapply_cached
from aether.providers.base import Provider

log = logging.getLogger("aether.registry")


class ProviderRegistry:
    def __init__(self, providers: list[Provider], catalog: ModelCatalog, sources=None):
        self.providers, self.catalog, self.sources = providers, catalog, sources or []

    async def refresh(self):
        async def safe(provider):
            try:
                return await provider.list_models()
            except Exception as exc:  # noqa: BLE001 - an offline provider must not block the others
                log.info("provider %s unavailable: %s", provider.name, exc)
                return []
        batches = await asyncio.gather(*(safe(p) for p in self.providers))
        found = [m for batch in batches for m in batch]
        for model in found:
            self.catalog.upsert(model)
        reapply_cached(self.catalog, self.sources)  # join cached benchmark data, no network
        return found
