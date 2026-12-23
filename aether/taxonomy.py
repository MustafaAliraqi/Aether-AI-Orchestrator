"""Which benchmark metrics are evidence for which kind of task.

Metric keys are "<source>:<name>" and hold 0..1 values (min-max within their source).
"direct" metrics measure the task type itself. When a model has none of them, the
general capability metrics are used as a *proxy* and the plan says so. Update this
table when a benchmark site versions its evaluations.
"""
from aether.schemas import TaskKind

# Local LLM Leaderboard (llb:) gives direct agentic coding scores for free (no Pro key):
# DeepSWE and Terminal-Bench 2.1 / 4.1 run real tasks graded in sandboxes by Harbor.
GENERAL_METRICS = ["llb:deepswe", "llb:tb21", "epoch:eci"]
DIRECT: dict[TaskKind, list[str]] = {
    TaskKind.GENERAL: GENERAL_METRICS,
    TaskKind.REASONING: ["llb:ple"],
    TaskKind.CODING: ["llb:deepswe", "llb:tb21", "llb:tb41"],
    TaskKind.MATH: [],
    TaskKind.RESEARCH: [],
    TaskKind.WRITING: [],
    TaskKind.EXTRACTION: [],
    TaskKind.CLASSIFICATION: [],
}


def derive_task_quality(metrics: dict[str, float], allow_proxy: bool = True):
    """Return (quality, basis, used) dicts keyed by task kind value."""
    quality: dict[str, float] = {}
    basis: dict[str, str] = {}
    used: dict[str, list[str]] = {}
    for kind in TaskKind:
        direct = [m for m in DIRECT[kind] if m in metrics]
        chosen, how = direct, "direct"
        if not chosen and allow_proxy:
            chosen, how = [m for m in GENERAL_METRICS if m in metrics], "proxy"
        if not chosen:
            continue
        quality[kind.value] = sum(metrics[m] for m in chosen) / len(chosen)
        basis[kind.value] = how
        used[kind.value] = chosen
    return quality, basis, used
