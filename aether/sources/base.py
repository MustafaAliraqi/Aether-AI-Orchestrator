from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class SourceRecord(BaseModel):
    source: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    exact_aliases: list[str] = Field(default_factory=list)  # full-string match only (no token matching)
    creator: str | None = None
    observed_at: str = ""
    raw: dict[str, float] = Field(default_factory=dict)  # metric key -> value as published
    metrics: dict[str, float] = Field(default_factory=dict)  # metric key -> 0..1 (min-max in source)
    input_cost_per_million: float | None = None
    output_cost_per_million: float | None = None
    tokens_per_second: float | None = None
    time_to_first_token_s: float | None = None
    hallucination_risk: float | None = None
    open_weights: bool | None = None
    license: str | None = None
    context_window: int | None = None


class SourceResult(BaseModel):
    records: list[SourceRecord]
    tier: str | None = None
    note: str | None = None


class BenchmarkSource(ABC):
    name: str
    label: str
    url: str
    attribution: str
    license_note: str

    @abstractmethod
    async def fetch(self) -> SourceResult: ...


def normalize(records: list[SourceRecord]) -> None:
    """Fill record.metrics with min-max normalised raw values (per metric, within a source).

    Scores from different benchmarks are never merged into one universal rank; each metric
    keeps its own scale and the task taxonomy decides which ones are evidence for what.
    """
    bounds: dict[str, tuple[float, float]] = {}
    for rec in records:
        for key, value in rec.raw.items():
            lo, hi = bounds.get(key, (value, value))
            bounds[key] = (min(lo, value), max(hi, value))
    for rec in records:
        rec.metrics = {key: (0.5 if bounds[key][1] == bounds[key][0]
                             else (value - bounds[key][0]) / (bounds[key][1] - bounds[key][0]))
                       for key, value in rec.raw.items()}
