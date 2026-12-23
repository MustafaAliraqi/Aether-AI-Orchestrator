from aether.matching import RecordIndex, split_name
from aether.sources import SourceRecord


def rec(name, *aliases):
    return SourceRecord(source="s", name=name, aliases=list(aliases))


def test_names_with_different_sizes_do_not_match():
    index = RecordIndex([rec("Qwen2.5 72B Instruct")])
    assert index.match(["qwen2.5:7b"])[0] == []
    assert index.match(["qwen2.5:72b-instruct-q4_K_M"])[0][0].name == "Qwen2.5 72B Instruct"


def test_versions_must_agree():
    index = RecordIndex([rec("Llama 3.1 8B Instruct")])
    assert index.match(["llama3.2:8b"])[0] == []
    assert index.match(["meta-llama/llama-3.1-8b-instruct"])[0]


def test_alias_match_beats_name_match():
    index = RecordIndex([rec("GLM-5.3 (Max)", "glm-5-3", "z-ai/glm-5.3")])
    records, how = index.match(["z-ai/glm-5.3"])
    assert how == "alias" and len(records) == 1


def test_reasoning_variants_are_ambiguous_for_a_plain_name():
    index = RecordIndex([rec("Qwen3 8B (Reasoning)"), rec("Qwen3 8B (Non-reasoning)")])
    records, how = index.match(["qwen/qwen3-8b"])
    assert how == "name" and len(records) == 2


def test_split_name_ignores_quantisation_and_noise():
    assert split_name("hf.co/Qwen/Qwen3-8B-GGUF:Q4_K_M")[0] == split_name("Qwen3 8B")[0]


def test_exact_aliases_match_by_full_string_only():
    r = SourceRecord(source="s", name="QUASAR Q4_K_M (llama.cpp, default)",
                     exact_aliases=["QUASAR-QAT/Qwen4-35B-A3B-GGUF"])
    index = RecordIndex([r])
    assert index.match(["quasar-qat/qwen4-35b-a3b-gguf"])[1] == "alias"
    assert index.match(["Qwen4-35B-A3B"])[0] == []  # repo basename does not leak into core tokens
