"""Model selection policy.

1. Hard filters: availability, access (open/free), task-specific evidence, price known,
   optional quality floor, latency and hallucination caps.
2. Evidence: if any candidate has *direct* evidence for the task kind, only those compete;
   otherwise proxy (general capability) evidence is used and flagged.
3. Performance band: candidates within `tolerance` of the best quality are treated as
   equivalent (tolerance is widest for easy tasks, tightest for hard ones).
4. Inside the band the cheaper model wins; reliability (low hallucination), speed and
   quality break the rest of the trade-off with configurable weights.
"""
from dataclasses import dataclass

from aether.config import settings
from aether.schemas import CandidateScore, ModelProfile, ModelSource, TaskSpec

DIFFICULTY_FACTOR = {"hard": 1.0, "medium": 2.0, "easy": 4.0}
UNKNOWN_RELIABILITY = 0.6
UNKNOWN_SPEED = 0.5


@dataclass(frozen=True)
class SelectionPolicy:
    tolerance: float = 0.04
    w_cost: float = 0.45
    w_reliability: float = 0.25
    w_speed: float = 0.10
    w_quality: float = 0.20
    access: str = "open_free"
    allow_proxy: bool = True

    @classmethod
    def from_settings(cls, access: str | None = None, tolerance: float | None = None):
        return cls(tolerance=settings.quality_regret_tolerance if tolerance is None else tolerance,
                   w_cost=settings.weight_cost, w_reliability=settings.weight_reliability,
                   w_speed=settings.weight_speed, w_quality=settings.weight_quality,
                   access=access or settings.default_access, allow_proxy=settings.allow_proxy_evidence)


def estimate_cost(model: ModelProfile, task: TaskSpec) -> float:
    unpriced = model.input_cost_per_million is None or model.output_cost_per_million is None
    if unpriced:
        return 0.0 if model.source in (ModelSource.LOCAL, ModelSource.FREE_TIER) else float("inf")
    return (task.estimated_input_tokens * model.input_cost_per_million
            + task.estimated_output_tokens * model.output_cost_per_million) / 1_000_000


def estimate_latency(model: ModelProfile, task: TaskSpec) -> float | None:
    if model.tokens_per_second:
        return (model.latency_s or 0.0) + task.estimated_output_tokens / model.tokens_per_second
    return model.latency_s


def _allowed(model: ModelProfile, policy: SelectionPolicy) -> bool:
    if policy.access == "any":
        return True
    return model.source in (ModelSource.LOCAL, ModelSource.FREE_TIER) or model.open_weights is True


def _reject(model: ModelProfile, task: TaskSpec, policy: SelectionPolicy) -> str | None:
    if not model.available:
        return "unavailable"
    if not _allowed(model, policy):
        return "not open-weights or free (access policy)"
    if model.capabilities and task.kind not in model.capabilities \
            and "general" not in [c.value for c in model.capabilities]:
        return f"no {task.kind.value} capability"
    quality = model.quality.get(task.kind.value)
    if quality is None:
        return "no task-specific evidence"
    if model.quality_basis.get(task.kind.value, "direct") == "proxy" and not policy.allow_proxy:
        return "only proxy evidence (strict mode)"
    if quality < task.min_quality:
        return f"quality {quality:.2f} below floor {task.min_quality:.2f}"
    if estimate_cost(model, task) == float("inf"):
        return "price unknown"
    latency = estimate_latency(model, task)
    if task.max_latency_s and latency and latency > task.max_latency_s:
        return f"estimated latency {latency:.1f}s exceeds {task.max_latency_s:.1f}s"
    if task.max_hallucination is not None and model.hallucination_risk is not None \
            and model.hallucination_risk > task.max_hallucination:
        return f"hallucination risk {model.hallucination_risk:.2f} above cap"
    return None


def rank_candidates(models: list[ModelProfile], task: TaskSpec, policy: SelectionPolicy | None = None):
    """Return (ranked CandidateScores best-first, [(model_id, reason)] rejected)."""
    policy = policy or SelectionPolicy.from_settings()
    pool, rejected = [], []
    for model in models:
        reason = _reject(model, task, policy)
        (rejected.append((model.id, reason)) if reason else pool.append(model))
    if not pool:
        return [], rejected
    direct = [m for m in pool if m.quality_basis.get(task.kind.value, "direct") == "direct"]
    basis = "direct" if direct else "proxy"
    pool = direct or pool
    best_q = max(m.quality[task.kind.value] for m in pool)
    tol = policy.tolerance * DIFFICULTY_FACTOR[task.difficulty]
    band = [m for m in pool if m.quality[task.kind.value] >= best_q - tol]
    for m in pool:
        if m not in band:
            rejected.append((m.id, f"outside performance band (>{tol:.2f} below best {best_q:.2f})"))
    costs = {m.id: estimate_cost(m, task) for m in band}
    lo, hi = min(costs.values()), max(costs.values())
    top = max(band, key=lambda m: m.quality[task.kind.value])
    scored = []
    for m in band:
        q = m.quality[task.kind.value]
        cost_s = 1.0 if hi == lo else 1 - (costs[m.id] - lo) / (hi - lo)
        rel = UNKNOWN_RELIABILITY if m.hallucination_risk is None else 1 - m.hallucination_risk
        speed = UNKNOWN_SPEED if not m.tokens_per_second else min(1.0, m.tokens_per_second / 100)
        pos = 1.0 if tol == 0 else max(0.0, 1 - (best_q - q) / tol)
        total = (policy.w_cost * cost_s + policy.w_reliability * rel
                 + policy.w_speed * speed + policy.w_quality * pos)
        reasons = [f"{basis} evidence for {task.kind.value}: quality {q:.2f} (best {best_q:.2f})"]
        if basis == "proxy":
            reasons.append("proxy evidence: general capability metrics, not task-specific")
        if m.hallucination_risk is None:
            reasons.append("hallucination risk unknown; conservative prior used")
        if not m.tokens_per_second:
            reasons.append("speed unknown; neutral prior used")
        if m.price_source == "reference":
            reasons.append("price is a benchmark-site reference, not your endpoint's")
        if m.source == ModelSource.LOCAL:
            reasons.append("local: no API cost; hardware and electricity not priced")
        if m.id != top.id and costs[top.id] > costs[m.id]:
            saved = costs[top.id] - costs[m.id]
            reasons.append(f"within {tol:.2f} of top-quality {top.id}; saves ${saved:.5f} per task")
        scored.append(CandidateScore(
            model_id=m.id, quality=q, reliability=rel, speed=speed, cost_efficiency=cost_s,
            total=total, estimated_cost_usd=costs[m.id], estimated_latency_s=estimate_latency(m, task),
            basis=basis, hallucination_known=m.hallucination_risk is not None,
            price_source=m.price_source, reasons=reasons))
    scored.sort(key=lambda s: (-s.total, s.estimated_cost_usd))
    return scored, rejected


def choose_model(models: list[ModelProfile], task: TaskSpec, policy: SelectionPolicy | None = None):
    ranked, _ = rank_candidates(models, task, policy)
    return ranked[0] if ranked else None
