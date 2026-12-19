from aether.schemas import ModelProfile, ModelSource, TaskKind, TaskSpec
from aether.scoring import choose_model, estimate_cost
def make_model(mid, quality, cost):
    return ModelProfile(id=mid, provider="test", model=mid, source=ModelSource.HOSTED, capabilities=[TaskKind.CODING], quality={"coding": quality}, input_cost_per_million=cost, output_cost_per_million=cost, tokens_per_second=50, hallucination_risk=.1)
def test_cheaper_model_wins_within_quality_regret():
    task = TaskSpec(id="t", description="code", kind=TaskKind.CODING, estimated_input_tokens=1000, estimated_output_tokens=1000)
    selected = choose_model([make_model("premium", .95, 10), make_model("value", .93, .2)], task)
    assert selected and selected.model_id == "value"
def test_unknown_quality_is_not_scored():
    task = TaskSpec(id="t", description="code", kind=TaskKind.CODING)
    model = ModelProfile(id="unknown", provider="p", model="m", capabilities=[TaskKind.CODING])
    assert choose_model([model], task) is None
def test_local_cost_is_zero():
    model = ModelProfile(id="local", provider="ollama", model="qwen", source=ModelSource.LOCAL, capabilities=[TaskKind.GENERAL])
    assert estimate_cost(model, TaskSpec(id="t", description="hi")) == 0
