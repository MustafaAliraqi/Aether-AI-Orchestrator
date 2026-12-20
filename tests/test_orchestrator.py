import asyncio
import json

import pytest
from conftest import FakeProvider, make_model

from aether.catalog import ModelCatalog
from aether.config import settings
from aether.orchestrator import Orchestrator
from aether.planner import parse_plan
from aether.schemas import RunRequest

PLAN = json.dumps({"tasks": [
    {"id": "t1", "description": "part one", "kind": "coding", "difficulty": "hard"},
    {"id": "t2", "description": "part two", "kind": "coding", "difficulty": "hard"},
    {"id": "t3", "description": "combine", "kind": "coding", "difficulty": "hard", "depends_on": ["t1", "t2"]}]})


def build(tmp_path, models, replies=None):
    catalog = ModelCatalog(str(tmp_path / "c.sqlite3"))
    for m in models:
        catalog.upsert(m)
    provider = FakeProvider(models, replies)
    return catalog, provider, Orchestrator(catalog, {"fake": provider})


async def test_independent_tasks_run_in_parallel_and_dependents_get_context(tmp_path):
    started = {}
    both_started = asyncio.Event()

    async def worker(prompt, system):
        name = prompt.split()[0:2]
        started[tuple(name)] = True
        if len(started) >= 2:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), 2)  # deadlocks unless t1 and t2 overlap
        return f"done {' '.join(name)}"

    _, provider, engine = build(tmp_path, [make_model("m", .9, 0.1)], {"m": worker})
    plan = await engine.plan(RunRequest(prompt="write code", use_llm_planner=False))
    assert plan.planner == "heuristic"
    plan.tasks = parse_plan(PLAN)  # a real DAG: t1 and t2 independent, t3 needs both
    for t in plan.tasks:
        plan.assignments[t.id] = plan.assignments["task-1"]
    results = await engine.run(RunRequest(prompt="x", plan=plan, use_llm_planner=False))
    assert [r.status for r in results] == ["completed"] * 3
    final_prompt = next(p for _, p, _ in provider.calls if p.startswith("combine"))
    assert "Result of t1" in final_prompt and "Result of t2" in final_prompt


async def test_llm_planner_agent_is_used_and_falls_back_on_garbage(tmp_path):
    planner = make_model("brain", .9, 0.01, kind="reasoning")
    worker = make_model("coder", .9, 0.01, kind="coding")
    _, provider, engine = build(tmp_path, [planner, worker],
                                {"brain": PLAN, "coder": "code!"})
    plan = await engine.plan(RunRequest(prompt="build me a thing"))
    assert plan.planner == "llm:brain" and len(plan.tasks) == 3
    assert plan.tasks[2].depends_on == ["t1", "t2"] and plan.assignments["t1"].model_id == "coder"
    assert provider.calls[0][2] and "planning agent" in provider.calls[0][2]

    _, _, engine = build(tmp_path / "b",
                         [planner, worker], {"brain": "no json here", "coder": "code!"})
    plan = await engine.plan(RunRequest(prompt="build me a thing"))
    assert plan.planner == "heuristic" and any("deterministic planner" in w for w in plan.warnings)


async def test_failed_task_skips_dependents_and_falls_back_to_next_model(tmp_path):
    good = make_model("good", .90, 0.2)
    flaky = make_model("flaky", .92, 0.1)  # cheaper and chosen first, but fails
    _, _, engine = build(tmp_path, [good, flaky], {"flaky": RuntimeError("boom")})
    results = await engine.run(RunRequest(prompt="write code\nthen more code", use_llm_planner=False))
    assert results[0].status == "completed" and results[0].model_id == "good" and results[0].attempts == 2

    _, _, engine = build(tmp_path / "x",
                         [flaky], {"flaky": RuntimeError("boom")})
    results = await engine.run(RunRequest(prompt="write code\nthen more code", use_llm_planner=False))
    assert [r.status for r in results] == ["failed", "skipped"]
    assert "boom" in results[0].error


async def test_empty_output_counts_as_failure(tmp_path):
    _, _, engine = build(tmp_path, [make_model("m", .9, .1)], {"m": "   "})
    (result,) = await engine.run(RunRequest(prompt="write code", use_llm_planner=False))
    assert result.status == "failed" and "empty output" in result.error


async def test_budget_is_enforced_and_unassigned_is_reported(tmp_path):
    _, _, engine = build(tmp_path, [make_model("pricey", .9, 1_000_000)])
    with pytest.raises(ValueError, match="exceeds budget"):
        await engine.run(RunRequest(prompt="write code", budget_usd=0.01, use_llm_planner=False))
    _, _, engine = build(tmp_path / "y", [])
    plan = await engine.plan(RunRequest(prompt="write code", use_llm_planner=False))
    assert plan.assignments["task-1"] is None and "no eligible model" in plan.warnings[0]
    (result,) = await engine.run(RunRequest(prompt="write code", use_llm_planner=False))
    assert result.status == "unassigned"


async def test_actual_cost_uses_reported_tokens(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "max_parallel_tasks", 2)
    _, _, engine = build(tmp_path, [make_model("m", .9, 10.0)])
    (result,) = await engine.run(RunRequest(prompt="write code", use_llm_planner=False))
    assert result.cost_estimated is False and result.cost_usd == pytest.approx((10 + 20) * 10 / 1e6)
