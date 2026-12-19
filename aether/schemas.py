from enum import StrEnum
from typing import Any
from pydantic import BaseModel, Field

class TaskKind(StrEnum):
    REASONING="reasoning"; CODING="coding"; RESEARCH="research"; WRITING="writing"
    EXTRACTION="extraction"; MATH="math"; CLASSIFICATION="classification"; GENERAL="general"
class ModelSource(StrEnum):
    LOCAL="local"; HOSTED="hosted"; FREE_TIER="free_tier"
class TaskSpec(BaseModel):
    id: str
    description: str
    kind: TaskKind = TaskKind.GENERAL
    depends_on: list[str] = Field(default_factory=list)
    expected_output: str = "text"
    min_quality: float = Field(default=0.65, ge=0, le=1)
    max_latency_s: float | None = None
    privacy: str = "standard"
    estimated_input_tokens: int = 1200
    estimated_output_tokens: int = 500
class ModelProfile(BaseModel):
    id: str
    provider: str
    model: str
    source: ModelSource = ModelSource.HOSTED
    capabilities: list[TaskKind] = Field(default_factory=lambda: [TaskKind.GENERAL])
    quality: dict[str,float] = Field(default_factory=dict)
    hallucination_risk: float | None = Field(default=None, ge=0, le=1)
    input_cost_per_million: float | None = Field(default=None, ge=0)
    output_cost_per_million: float | None = Field(default=None, ge=0)
    tokens_per_second: float | None = Field(default=None, gt=0)
    latency_s: float | None = Field(default=None, ge=0)
    context_window: int | None = Field(default=None, gt=0)
    available: bool = True
    license: str | None = None
    evidence: list[dict[str,Any]] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
class CandidateScore(BaseModel):
    model_id: str
    quality: float
    reliability: float
    speed: float
    cost_efficiency: float
    total: float
    estimated_cost_usd: float
    estimated_latency_s: float | None
    reasons: list[str] = Field(default_factory=list)
class PlanResponse(BaseModel):
    tasks: list[TaskSpec]
    assignments: dict[str,CandidateScore | None]
    estimated_cost_usd: float
    warnings: list[str] = Field(default_factory=list)
class RunRequest(BaseModel):
    prompt: str = Field(min_length=1,max_length=100000)
    budget_usd: float | None = Field(default=None,gt=0)
    allow_hosted: bool = True
    allow_local: bool = True
    verify: bool = False
class TaskResult(BaseModel):
    task_id: str
    model_id: str | None
    output: str
    status: str
    latency_s: float
    cost_usd: float
    attempts: int = 1
    error: str | None = None
    verification: dict[str,Any] | None = None
