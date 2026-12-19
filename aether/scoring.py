from aether.schemas import CandidateScore, ModelProfile, ModelSource, TaskSpec
from aether.config import settings

def estimate_cost(model: ModelProfile, task: TaskSpec) -> float:
    if model.source == ModelSource.LOCAL and (
        model.input_cost_per_million is None or model.output_cost_per_million is None
    ):
        return 0.0
    if model.input_cost_per_million is None or model.output_cost_per_million is None:
        return 0.0 if model.source == ModelSource.FREE_TIER else float("inf")
    return (task.estimated_input_tokens * model.input_cost_per_million
            + task.estimated_output_tokens * model.output_cost_per_million) / 1_000_000

def score_model(model: ModelProfile, task: TaskSpec):
    if not model.available:
        return None
    if model.capabilities and task.kind not in model.capabilities and "general" not in [x.value for x in model.capabilities]:
        return None
    quality = model.quality.get(task.kind.value, model.quality.get("general"))
    if quality is None or quality < task.min_quality:
        return None
    cost = estimate_cost(model, task)
    if cost == float("inf"):
        return None
    reliability = 1 - model.hallucination_risk if model.hallucination_risk is not None else 0.65
    speed = min(1, model.tokens_per_second / 100) if model.tokens_per_second is not None else 0.5
    if task.max_latency_s and model.latency_s and model.latency_s > task.max_latency_s:
        return None
    local_cost_unknown = model.source == ModelSource.LOCAL and (
        model.input_cost_per_million is None or model.output_cost_per_million is None)
    efficiency = 0.5 if local_cost_unknown else 1 / (1 + cost * 1000)
    total = 0.55 * quality + 0.20 * reliability + 0.15 * speed + 0.10 * efficiency
    reasons = [f"task quality evidence: {quality:.2f}"]
    if model.hallucination_risk is None:
        reasons.append("hallucination risk unknown; conservative prior used")
    if model.tokens_per_second is None:
        reasons.append("throughput unknown; neutral speed prior used")
    if local_cost_unknown:
        reasons.append("local hardware and electricity cost unknown; neutral cost prior used")
    return CandidateScore(model_id=model.id, quality=quality, reliability=reliability,
        speed=speed, cost_efficiency=efficiency, total=total,
        estimated_cost_usd=cost, estimated_latency_s=model.latency_s, reasons=reasons)

def choose_model(models: list[ModelProfile], task: TaskSpec):
    ranked = [score for model in models if (score := score_model(model, task)) is not None]
    if not ranked:
        return None
    ranked.sort(key=lambda score: score.total, reverse=True)
    best = ranked[0]
    near = [score for score in ranked
            if score.quality >= best.quality - settings.quality_regret_tolerance]
    return min(near, key=lambda score: (score.estimated_cost_usd, -score.total))
