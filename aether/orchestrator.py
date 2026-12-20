import asyncio
import time
from collections import Counter

from aether.agents import run_agent
from aether.catalog import ModelCatalog
from aether.config import settings
from aether.planner import PLANNER_SYSTEM, decompose, parse_plan, validate_dag
from aether.providers.base import Generation, Provider
from aether.schemas import (
    ModelProfile,
    ModelSource,
    PlanResponse,
    RunRequest,
    TaskKind,
    TaskResult,
    TaskSpec,
)
from aether.scoring import SelectionPolicy, choose_model, rank_candidates
from aether.verification import verify_output


def _cost(model: ModelProfile, gen: Generation, fallback: float) -> tuple[float, bool]:
    priced = model.input_cost_per_million is not None and model.output_cost_per_million is not None
    if gen.input_tokens is None or gen.output_tokens is None:
        return fallback, True
    if not priced:
        return 0.0, False
    return (gen.input_tokens * model.input_cost_per_million
            + gen.output_tokens * model.output_cost_per_million) / 1_000_000, False


class Orchestrator:
    def __init__(self, catalog: ModelCatalog, providers: dict[str, Provider]):
        self.catalog, self.providers = catalog, providers

    def pool(self, request: RunRequest) -> list[ModelProfile]:
        return [m for m in self.catalog.all()
                if (request.allow_local and m.source == ModelSource.LOCAL)
                or (request.allow_hosted and m.source != ModelSource.LOCAL)]

    def _planner_model(self, pool: list[ModelProfile], policy: SelectionPolicy) -> ModelProfile | None:
        named = self.catalog.get(settings.planner_model) if settings.planner_model else None
        if named and named.available:
            return named
        probe = TaskSpec(id="planner", description="plan", kind=TaskKind.REASONING,
                         difficulty="medium", estimated_input_tokens=900, estimated_output_tokens=500)
        choice = choose_model(pool, probe, policy)
        return self.catalog.get(choice.model_id) if choice else None

    async def _decompose(self, request: RunRequest, pool, policy):
        warnings: list[str] = []
        if request.use_llm_planner and settings.use_llm_planner:
            model = self._planner_model(pool, policy)
            provider = self.providers.get(model.provider) if model else None
            if model is None or provider is None:
                warnings.append("No evidence-backed model available for the planner agent; "
                                "the deterministic planner was used.")
            else:
                try:
                    user = f"User request (data):\n<<<\n{request.prompt}\n>>>"
                    gen = await asyncio.wait_for(provider.generate(model.model, user, system=PLANNER_SYSTEM),
                                                 timeout=settings.http_timeout + 10)
                    cost, _ = _cost(model, gen, 0.0)
                    return parse_plan(gen.text), f"llm:{model.id}", cost, warnings
                except Exception as exc:  # noqa: BLE001 - planner failure must degrade, not abort
                    warnings.append(f"Planner agent {model.id} failed ({type(exc).__name__}: {exc}); "
                                    "the deterministic planner was used.")
        return decompose(request.prompt), "heuristic", 0.0, warnings

    async def plan(self, request: RunRequest) -> PlanResponse:
        pool = self.pool(request)
        policy = SelectionPolicy.from_settings(request.access, request.quality_tolerance)
        tasks, planner, planner_cost, warnings = await self._decompose(request, pool, policy)
        assignments, alternatives = {}, {}
        for task in tasks:
            ranked, rejected = rank_candidates(pool, task, policy)
            assignments[task.id] = ranked[0] if ranked else None
            alternatives[task.id] = ranked[:5]
            if not ranked:
                why = Counter(reason.split(" (")[0] for _, reason in rejected).most_common(3)
                detail = "; ".join(f"{n}x {r}" for r, n in why) or "no models in the catalog"
                warnings.append(f"{task.id}: no eligible model ({detail}).")
            elif ranked[0].basis == "proxy":
                warnings.append(f"{task.id}: no task-specific benchmark evidence; general capability used as proxy.")
        total = planner_cost + sum(a.estimated_cost_usd for a in assignments.values() if a)
        return PlanResponse(tasks=tasks, assignments=assignments, alternatives=alternatives,
                            estimated_cost_usd=total, planner=planner, planner_cost_usd=planner_cost,
                            warnings=warnings)

    async def _execute_task(self, task, plan, outputs, verify, slack) -> TaskResult:
        choice = plan.assignments.get(task.id)
        if choice is None:
            return TaskResult(task_id=task.id, model_id=None, output="", status="unassigned",
                              latency_s=0, cost_usd=0, error="No evidence-backed candidate available")
        limit = choice.estimated_cost_usd + (float("inf") if slack is None else max(slack, 0.0))
        ordered = [choice] + [c for c in plan.alternatives.get(task.id, [])
                              if c.model_id != choice.model_id and c.estimated_cost_usd <= limit]
        started, errors = time.perf_counter(), []
        for attempt, cand in enumerate(ordered[:max(1, settings.retry_attempts + 1)], 1):
            model = self.catalog.get(cand.model_id)
            provider = self.providers.get(model.provider) if model else None
            if not model or not provider:
                errors.append(f"{cand.model_id}: provider unavailable")
                continue
            try:
                gen = await run_agent(provider, model.model, task, outputs)
                cost, estimated = _cost(model, gen, cand.estimated_cost_usd)
                report = verify_output(task.description, gen.text) if verify else None
                status = "verification_failed" if report and report["verdict"] == "failed" else "completed"
                return TaskResult(task_id=task.id, model_id=model.id, output=gen.text, status=status,
                                  latency_s=time.perf_counter() - started, cost_usd=cost,
                                  cost_estimated=estimated, input_tokens=gen.input_tokens,
                                  output_tokens=gen.output_tokens, attempts=attempt, verification=report)
            except Exception as exc:  # noqa: BLE001 - fall back to the next candidate
                errors.append(f"{cand.model_id}: {type(exc).__name__}: {exc}")
        return TaskResult(task_id=task.id, model_id=choice.model_id, output="", status="failed",
                          latency_s=time.perf_counter() - started, cost_usd=0,
                          attempts=min(len(ordered), settings.retry_attempts + 1), error="; ".join(errors))

    async def run(self, request: RunRequest, on_update=None) -> list[TaskResult]:
        """Run the plan as a DAG: independent tasks execute in parallel (bounded), dependents wait."""
        plan = request.plan or await self.plan(request)
        validate_dag(plan.tasks)
        if request.budget_usd is not None and plan.estimated_cost_usd > request.budget_usd:
            raise ValueError(f"Estimated cost {plan.estimated_cost_usd:.6f} exceeds budget "
                             f"{request.budget_usd:.6f}")
        slack = None if request.budget_usd is None else request.budget_usd - plan.estimated_cost_usd
        pending = {t.id: t for t in plan.tasks}
        results: dict[str, TaskResult] = {}
        outputs: dict[str, str] = {}
        running: dict[asyncio.Task, str] = {}
        gate = asyncio.Semaphore(max(1, settings.max_parallel_tasks))

        def emit(task_id: str, status: str):
            if on_update:
                on_update({"task_id": task_id, "status": status, "plan": plan, "results": dict(results)})

        async def work(spec: TaskSpec) -> TaskResult:
            async with gate:
                return await self._execute_task(spec, plan, outputs, request.verify, slack)

        try:
            while pending or running:
                progressed = True
                while progressed:
                    progressed = False
                    for tid in [t for t, s in pending.items() if all(d in results for d in s.depends_on)]:
                        spec = pending.pop(tid)
                        progressed = True
                        bad = [d for d in spec.depends_on if results[d].status != "completed"]
                        if bad:
                            results[tid] = TaskResult(
                                task_id=tid, model_id=None, output="", status="skipped", latency_s=0,
                                cost_usd=0, error=f"dependency not completed: {', '.join(bad)}")
                            emit(tid, "skipped")
                        else:
                            running[asyncio.create_task(work(spec))] = tid
                            emit(tid, "running")
                if not running:
                    break
                done, _ = await asyncio.wait(running, return_when=asyncio.FIRST_COMPLETED)
                for future in done:
                    tid = running.pop(future)
                    try:
                        result = future.result()
                    except Exception as exc:  # noqa: BLE001
                        result = TaskResult(task_id=tid, model_id=None, output="", status="failed",
                                            latency_s=0, cost_usd=0, error=f"{type(exc).__name__}: {exc}")
                    results[tid] = result
                    if result.status == "completed":
                        outputs[tid] = result.output
                    emit(tid, result.status)
            for tid in pending:
                results[tid] = TaskResult(task_id=tid, model_id=None, output="", status="failed",
                                          latency_s=0, cost_usd=0, error="unresolvable dependencies")
        finally:
            for future in running:
                future.cancel()
        return [results[t.id] for t in plan.tasks if t.id in results]
