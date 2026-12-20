from conftest import make_model

from aether.schemas import ModelProfile, ModelSource, TaskKind, TaskSpec
from aether.scoring import SelectionPolicy, choose_model, estimate_cost, rank_candidates


def task(**kw):
    kw = {"id": "t", "description": "code", "kind": TaskKind.CODING, "estimated_input_tokens": 1000,
          "estimated_output_tokens": 1000, **kw}
    return TaskSpec(**kw)


def test_cheaper_model_wins_within_quality_regret():
    selected = choose_model([make_model("premium", .95, 10), make_model("value", .93, .2)], task())
    assert selected and selected.model_id == "value"
    assert any("saves" in r for r in selected.reasons)


def test_clearly_better_model_wins_even_if_pricier():
    selected = choose_model([make_model("premium", .95, 10), make_model("cheap", .60, .1)], task())
    assert selected.model_id == "premium"


def test_tolerance_is_tight_for_hard_and_wide_for_easy_tasks():
    models = [make_model("top", .90, 10), make_model("mid", .78, .1)]
    assert choose_model(models, task(difficulty="hard")).model_id == "top"
    assert choose_model(models, task(difficulty="easy")).model_id == "mid"


def test_low_hallucination_and_speed_break_ties_inside_the_band():
    a = make_model("a", .90, 1, halluc=.40, tps=20)
    b = make_model("b", .90, 1, halluc=.05, tps=90)
    assert choose_model([a, b], task()).model_id == "b"


def test_unknown_quality_is_not_scored():
    model = ModelProfile(id="unknown", provider="p", model="m", capabilities=[TaskKind.CODING])
    assert choose_model([model], task()) is None


def test_open_free_access_excludes_closed_paid_models_unless_any():
    closed = make_model("closed", .99, 5, open_weights=False)
    unknown = make_model("unknown", .98, 5, open_weights=None)
    open_ = make_model("open", .70, 1, open_weights=True)
    assert choose_model([closed, unknown, open_], task()).model_id == "open"
    assert choose_model([closed, open_], task(), SelectionPolicy(access="any")).model_id == "closed"
    free = make_model("free", .5, 0, source=ModelSource.FREE_TIER, open_weights=None)
    assert choose_model([free], task()).model_id == "free"


def test_direct_evidence_beats_proxy_and_proxy_is_flagged():
    proxy = make_model("proxy", .99, 0, basis="proxy")
    direct = make_model("direct", .60, 1, basis="direct")
    assert choose_model([proxy, direct], task()).model_id == "direct"
    only_proxy = choose_model([proxy], task())
    assert only_proxy.basis == "proxy" and any("proxy" in r for r in only_proxy.reasons)
    assert choose_model([proxy], task(), SelectionPolicy(allow_proxy=False)) is None


def test_filters_report_why_models_were_rejected():
    models = [make_model("slow", .9, 1, tps=1), make_model("halluc", .9, 1, halluc=.9),
              make_model("floor", .2, 1), make_model("ok", .9, 1, tps=100, halluc=.1)]
    ranked, rejected = rank_candidates(
        models, task(max_latency_s=5, max_hallucination=.3, min_quality=.5, estimated_output_tokens=500))
    assert [c.model_id for c in ranked] == ["ok"]
    reasons = dict(rejected)
    assert "latency" in reasons["slow"] and "hallucination" in reasons["halluc"] and "floor" in reasons["floor"]


def test_unpriced_hosted_model_is_rejected_but_local_and_free_cost_zero():
    hosted = ModelProfile(id="h", provider="p", model="h", quality={"coding": .9}, open_weights=True,
                          capabilities=[TaskKind.CODING])
    local = ModelProfile(id="local", provider="ollama", model="q", source=ModelSource.LOCAL,
                         capabilities=[TaskKind.GENERAL])
    assert estimate_cost(local, task()) == 0
    assert estimate_cost(hosted, task()) == float("inf")
    assert choose_model([hosted], task()) is None
