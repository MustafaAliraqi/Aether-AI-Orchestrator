import time
from aether.catalog import ModelCatalog
from aether.planner import decompose
from aether.providers.base import Provider
from aether.schemas import ModelSource, PlanResponse, RunRequest, TaskResult
from aether.scoring import choose_model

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

    async def run(self, request: RunRequest):
        plan = self.plan(request.prompt, request.allow_local, request.allow_hosted)
        if request.budget_usd is not None and plan.estimated_cost_usd > request.budget_usd:
            raise ValueError(f"Estimated cost {plan.estimated_cost_usd:.6f} exceeds budget {request.budget_usd:.6f}")
        results, outputs = [], {}
        for task in plan.tasks:
            choice = plan.assignments.get(task.id)
            if choice is None:
                results.append(TaskResult(task_id=task.id, model_id=None, output="",
                    status="unassigned", latency_s=0, cost_usd=0,
                    error="No evidence-backed candidate available")); continue
            model = self.catalog.get(choice.model_id)
            provider = self.providers.get(model.provider) if model else None
            if not model or not provider:
                results.append(TaskResult(task_id=task.id, model_id=choice.model_id, output="",
                    status="unavailable", latency_s=0, cost_usd=0, error="Provider unavailable")); continue
            context = "\n\n".join(outputs[d] for d in task.depends_on if d in outputs)
            prompt = task.description + (f"\n\nPrior results:\n{context}" if context else "")
            start = time.perf_counter()
            try:
                output = await provider.generate(model.model, prompt)
                results.append(TaskResult(task_id=task.id, model_id=model.id, output=output,
                    status="completed", latency_s=time.perf_counter()-start,
                    cost_usd=choice.estimated_cost_usd))
                outputs[task.id] = output
            except Exception as exc:
                results.append(TaskResult(task_id=task.id, model_id=model.id, output="",
                    status="failed", latency_s=time.perf_counter()-start, cost_usd=0, error=str(exc)))
        return results
