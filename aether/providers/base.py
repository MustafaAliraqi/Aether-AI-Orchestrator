from abc import ABC, abstractmethod
from aether.schemas import ModelProfile

class Provider(ABC):
    name: str
    @abstractmethod
    async def list_models(self) -> list[ModelProfile]: ...
    @abstractmethod
    async def generate(self, model: str, prompt: str) -> str: ...
