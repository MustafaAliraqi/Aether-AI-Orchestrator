import json

import pytest

from aether.planner import classify, decompose, parse_plan, validate_dag
from aether.schemas import TaskKind, TaskSpec


def test_arabic_coding_classification():
    assert classify("ابني تطبيق لإدارة المهام") == TaskKind.CODING


def test_multiline_fallback_chains_tasks():
    tasks = decompose("Research the topic\nWrite a summary")
    assert len(tasks) == 2 and tasks[1].depends_on == [tasks[0].id]


def plan_json(tasks):
    return "Here you go:\n```json\n" + json.dumps({"tasks": tasks}) + "\n```"


def test_parse_plan_builds_a_parallel_dag_and_clamps_values():
    text = plan_json([
        {"id": "t1", "description": "research A", "kind": "research", "difficulty": "hard",
         "max_hallucination": 0.01},
        {"id": "t2", "description": "research B", "kind": "bogus", "estimated_output_tokens": 10**9},
        {"id": "t3", "description": "merge", "kind": "writing", "depends_on": ["t1", "t2"]}])
    t1, t2, t3 = parse_plan(text)
    assert t1.depends_on == [] and t2.depends_on == [] and t3.depends_on == ["t1", "t2"]
    assert t2.kind == TaskKind.GENERAL and t2.estimated_output_tokens <= 50_000
    assert t1.max_hallucination == 0.05


@pytest.mark.parametrize("tasks", [
    [{"id": "a", "description": "x", "depends_on": ["b"]}, {"id": "b", "description": "y", "depends_on": ["a"]}],
    [{"id": "a", "description": "x", "depends_on": ["zzz"]}],
    [{"id": "a", "description": "x"}, {"id": "a", "description": "y"}],
    [],
])
def test_parse_plan_rejects_invalid_graphs(tasks):
    with pytest.raises(ValueError):
        parse_plan(plan_json(tasks))


def test_parse_plan_rejects_non_json():
    with pytest.raises(ValueError):
        parse_plan("I think you should just do it.")


def test_validate_dag_detects_self_dependency():
    with pytest.raises(ValueError):
        validate_dag([TaskSpec(id="a", description="x", depends_on=["a"])])
