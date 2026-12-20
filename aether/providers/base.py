from abc import ABC, abstractmethod
from dataclasses import dataclass

from aether.schemas import ModelProfile


@dataclass
class Generation:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class Provider(ABC):
    name: str

    @abstractmethod
    async def list_models(self) -> list[ModelProfile]: ...

    @abstractmethod
    async def generate(self, model: str, prompt: str, system: str | None = None) -> Generation: ...
