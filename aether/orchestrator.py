import asyncio
import time
from aether.catalog import ModelCatalog
from aether.config import settings
from aether.planner import decompose
from aether.providers.base import Provider
from aether.schemas import ModelSource, PlanResponse, RunRequest, TaskResult
from aether.scoring import choose_model
from aether.verification import verify_output

class Orchestrator:
    def __init__(self, catalog: ModelCatalog, providers: dict[str, Provider]):
        self.catalog, self.providers = catalog, providers

    def plan(self, prompt: str, allow_local: bool = True, allow_hosted: bool = True):
        tasks = decompose(prompt)
        candidates = [m for m in self.catalog.all()
                      if (allow_local and m.source == ModelSource.LOCAL)
                      or (allow_hosted and m.source != ModelSource.LOCAL)]
        assignments = {task.id: choose_model(candidates, task) for task in tasks}
        cost = sum(x.estimated_cost_usd for x in assignments.values() if x)
        warnings = ["No model has sufficient task-specific benchmark evidence."
                    for x in assignments.values() if x is None]
        return PlanResponse(tasks=tasks, assignments=assignments,
                            estimated_cost_usd=cost, warnings=warnings)

    async def _execute_task(self, task, choice, outputs, verify):
        if choice is None:
            return TaskResult(task_id=task.id, model_id=None, output="", status="unassigned",
                latency_s=0, cost_usd=0, error="No evidence-backed candidate available")
        ranked = sorted(
            (s for m in self.catalog.all() if (s := choose_model([m], task)) is not None),
            key=lambda s: (s.estimated_cost_usd, -s.total))
        if not ranked:
            ranked = [choice]
        context = "\n\n".join(outputs[d] for d in task.depends_on if d in outputs)
        prompt = task.description + (f"\n\nPrior results:\n{context}" if context else "")
        errors, started = [], time.perf_counter()
        for attempt, candidate in enumerate(ranked[:max(1, settings.retry_attempts + 1)], 1):
            model = self.catalog.get(candidate.model_id)
            provider = self.providers.get(model.provider) if model else None
            if not model or not provider:
                errors.append(f"{candidate.model_id}: provider unavailable")
                continue
            try:
                output = await provider.generate(model.model, prompt)
                report = verify_output(prompt, output) if verify else None
                status = "completed"
                if report and report["verdict"] == "failed":
                    status = "verification_failed"
                return TaskResult(task_id=task.id, model_id=model.id, output=output,
                    status=status, latency_s=time.perf_counter()-started,
                    cost_usd=candidate.estimated_cost_usd, attempts=attempt,
                    verification=report)
            except Exception as exc:
                errors.append(f"{model.id}: {type(exc).__name__}: {exc}")
        return TaskResult(task_id=task.id, model_id=choice.model_id, output="", status="failed",
            latency_s=time.perf_counter()-started, cost_usd=0,
            attempts=min(len(ranked), settings.retry_attempts + 1), error="; ".join(errors))

    async def run(self, request: RunRequest):
        plan = self.plan(request.prompt, request.allow_local, request.allow_hosted)
        if request.budget_usd is not None and plan.estimated_cost_usd > request.budget_usd:
            raise ValueError(f"Estimated cost {plan.estimated_cost_usd:.6f} exceeds budget {request.budget_usd:.6f}")
        outputs, results = {}, []
        for task in plan.tasks:
            result = await self._execute_task(task, plan.assignments.get(task.id), outputs, request.verify)
            results.append(result)
            if result.status == "completed":
                outputs[task.id] = result.output
        return results
