from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class TaskKind(StrEnum):
    REASONING = "reasoning"; CODING = "coding"; RESEARCH = "research"; WRITING = "writing"
    EXTRACTION = "extraction"; MATH = "math"; CLASSIFICATION = "classification"; GENERAL = "general"


class ModelSource(StrEnum):
    LOCAL = "local"; HOSTED = "hosted"; FREE_TIER = "free_tier"


Difficulty = Literal["easy", "medium", "hard"]
Access = Literal["open_free", "any"]


class TaskSpec(BaseModel):
    id: str
    description: str
    kind: TaskKind = TaskKind.GENERAL
    difficulty: Difficulty = "medium"
    depends_on: list[str] = Field(default_factory=list)
    expected_output: str = "text"
    min_quality: float = Field(default=0.0, ge=0, le=1)  # optional absolute floor (0 = off)
    max_hallucination: float | None = Field(default=None, ge=0, le=1)
    max_latency_s: float | None = None
    privacy: str = "standard"
    estimated_input_tokens: int = Field(default=1200, ge=1, le=2_000_000)
    estimated_output_tokens: int = Field(default=500, ge=1, le=500_000)


class ModelProfile(BaseModel):
    id: str
    provider: str
    model: str
    source: ModelSource = ModelSource.HOSTED
    capabilities: list[TaskKind] = Field(default_factory=lambda: [TaskKind.GENERAL])
    aliases: list[str] = Field(default_factory=list)  # ids used to join benchmark records
    quality: dict[str, float] = Field(default_factory=dict)  # task kind -> 0..1
    quality_basis: dict[str, str] = Field(default_factory=dict)  # task kind -> direct|proxy
    metrics: dict[str, float] = Field(default_factory=dict)  # "source:metric" -> 0..1
    hallucination_risk: float | None = Field(default=None, ge=0, le=1)
    open_weights: bool | None = None
    input_cost_per_million: float | None = Field(default=None, ge=0)
    output_cost_per_million: float | None = Field(default=None, ge=0)
    price_source: str | None = None  # None/"provider" = your endpoint, "reference" = benchmark site
    tokens_per_second: float | None = Field(default=None, gt=0)
    latency_s: float | None = Field(default=None, ge=0)
    context_window: int | None = Field(default=None, gt=0)
    available: bool = True
    license: str | None = None
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class CandidateScore(BaseModel):
    model_id: str
    quality: float
    reliability: float
    speed: float
    cost_efficiency: float
    total: float
    estimated_cost_usd: float
    estimated_latency_s: float | None = None
    basis: str = "direct"
    hallucination_known: bool = False
    price_source: str | None = None
    reasons: list[str] = Field(default_factory=list)


class PlanResponse(BaseModel):
    tasks: list[TaskSpec]
    assignments: dict[str, CandidateScore | None]
    alternatives: dict[str, list[CandidateScore]] = Field(default_factory=dict)
    estimated_cost_usd: float
    planner: str = "heuristic"
    planner_cost_usd: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class RunRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=100000)
    budget_usd: float | None = Field(default=None, gt=0)
    allow_hosted: bool = True
    allow_local: bool = True
    verify: bool = False
    access: Access = "open_free"
    quality_tolerance: float | None = Field(default=None, ge=0, le=0.5)
    use_llm_planner: bool = True
    plan: PlanResponse | None = None  # run a plan the user already reviewed


class TaskResult(BaseModel):
    task_id: str
    model_id: str | None
    output: str
    status: str
    latency_s: float
    cost_usd: float
    cost_estimated: bool = True
    input_tokens: int | None = None
    output_tokens: int | None = None
    attempts: int = 1
    error: str | None = None
    verification: dict[str, Any] | None = None
