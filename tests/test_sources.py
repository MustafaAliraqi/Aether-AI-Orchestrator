import io
import zipfile

import httpx
import pytest

from aether.sources import EpochSource, LocalLLMLeaderboardSource
from aether.sources.epoch import parse_zip
from aether.sources.local_llm_leaderboard import BOARD_FILES, parse_leaderboard


def sample_boards():
    boards = {
        "index": [
            {"model": "Qwen4 Q4_K_M (llama.cpp, default)",
             "deepswe_model": "Qwen4 Q4_K_M (llama.cpp, default, Pi)", "index": 45.0},
        ],
        "results": [
            {"model": "Qwen4 Q4_K_M (llama.cpp, default, Pi)", "base_model": "Qwen4-35B-A3B",
             "quant": "Q4_K_M", "engine": "llama.cpp", "pass_rate": 40.0, "cost_per_task": 1.25},
            {"model": "DeepSeek FP8 (API, default, Pi)", "base_model": "DeepSeek-V4",
             "quant": "FP8", "engine": "API", "pass_rate": 80.0},
        ],
        "tb21": [
            {"model": "Qwen4 Q4_K_M (llama.cpp, default)", "org": "unsloth", "family": "Qwen4-35B-A3B",
             "base_model": "Qwen4-35B-A3B", "quant": "Q4_K_M", "engine": "llama.cpp",
             "repo": "unsloth/Qwen4-35B-A3B-GGUF", "tb21_score": 50.0, "tb21_status": "done"},
            {"model": "Qwen4 ThinkingCap FP8 (vLLM, default)", "org": "bottlecapai",
             "family": "ThinkingCap", "base_model": "Qwen4-35B-A3B", "quant": "FP8",
             "engine": "vLLM", "repo": "bottlecapai/ThinkingCap-Qwen4-35B-A3B-FP8",
             "tb21_score": 65.0, "tb21_status": "done"},
            {"model": "DeepSeek FP8 (API, default)", "org": "deepseek-ai", "base_model": "DeepSeek-V4",
             "quant": "FP8", "engine": "API", "repo": "deepseek-ai/DeepSeek-V4",
             "tb21_score": 90.0, "tb21_status": "done"},
            {"model": "Still Running (llama.cpp, default)", "base_model": "Unknown",
             "quant": "Q4_K_M", "engine": "llama.cpp", "tb21_score": None, "tb21_status": "running"},
        ],
        "tb41": [
            {"model": "Qwen4 Q4_K_M (llama.cpp, default)", "base_model": "Qwen4-35B-A3B",
             "quant": "Q4_K_M", "engine": "llama.cpp", "tb41_score": 30.0, "tb41_status": "done"},
        ],
        "ple": [
            {"model": "Qwen4 Q4_K_M (llama.cpp, default)", "ple_score": None, "ple_scored": 5},
        ],
    }
    meta = {"index": [{"label": "updated", "value": "2026-12-23 00:58 UTC"}]}
    return boards, meta


def test_llb_parse_links_boards_and_keeps_nulls_unknown():
    boards, meta = sample_boards()
    recs = parse_leaderboard(boards, meta)
    by_name = {r.name: r for r in recs}
    assert "Still Running (llama.cpp, default)" not in by_name  # all-null row skipped

    qwen = by_name["Qwen4 Q4_K_M (llama.cpp, default)"]
    assert qwen.raw == {"llb:deepswe": 40.0, "llb:tb21": 50.0, "llb:tb41": 30.0}  # PLE null absent
    assert "llb:ple" not in qwen.metrics
    assert qwen.observed_at == "2026-12-23"
    assert qwen.open_weights is True
    assert "Qwen4-35B-A3B" in qwen.aliases
    assert "unsloth/Qwen4-35B-A3B-GGUF" in qwen.exact_aliases
    # Benchmark task cost must never be turned into a token price or throughput.
    assert qwen.input_cost_per_million is None and qwen.output_cost_per_million is None
    assert qwen.tokens_per_second is None

    ds = by_name["DeepSeek FP8 (API, default)"]
    assert ds.raw == {"llb:deepswe": 80.0, "llb:tb21": 90.0}
    assert ds.open_weights is None  # API row: open-weight flag left to Epoch/provider

    # Min-max normalised 0..1 metrics, with raw published 0-100 values preserved.
    assert ds.metrics["llb:tb21"] == 1.0 and qwen.metrics["llb:tb21"] == 0.0
    assert by_name["Qwen4 ThinkingCap FP8 (vLLM, default)"].metrics["llb:tb21"] == pytest.approx(0.375)


def test_llb_finetunes_do_not_pollute_base_matching_and_repos_match_exactly():
    from aether.matching import RecordIndex

    boards, meta = sample_boards()
    recs = parse_leaderboard(boards, meta)
    # Add a QAT fine-tune whose repo basename looks like the base GGUF.
    boards["tb21"].append({
        "model": "Qwen4 QUASAR Q4_K_M (llama.cpp, default)", "base_model": "Qwen4-35B-A3B",
        "quant": "Q4_K_M", "engine": "llama.cpp", "repo": "QUASAR-QAT/Qwen4-35B-A3B-GGUF",
        "tb21_score": 10.0})
    recs = parse_leaderboard(boards, meta)
    index = RecordIndex(recs)

    hits, _ = index.match(["qwen4:35b-a3b"])
    assert hits and all("QUASAR" not in h.name and "ThinkingCap" not in h.name for h in hits)

    exact, how = index.match(["QUASAR-QAT/Qwen4-35B-A3B-GGUF"])
    assert how == "alias" and [h.name for h in exact] == ["Qwen4 QUASAR Q4_K_M (llama.cpp, default)"]

    tc, how = index.match(["bottlecapai/ThinkingCap-Qwen4-35B-A3B-FP8"])
    assert how == "alias" and len(tc) == 1 and "ThinkingCap" in tc[0].name


async def test_llb_fetch_downloads_public_json_without_api_key():
    boards, meta = sample_boards()
    by_file = {filename: boards[name] for name, filename in BOARD_FILES.items()}
    seen = []

    def handler(request: httpx.Request):
        seen.append(request.url.path)
        assert "x-api-key" not in request.headers and "authorization" not in request.headers
        name = request.url.path.rsplit("/", 1)[-1]
        if name not in by_file:
            return httpx.Response(404)
        return httpx.Response(200, json={"rows": by_file[name], "meta": meta["index"]})

    source = LocalLLMLeaderboardSource(
        "https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard",
        transport=httpx.MockTransport(handler))
    result = await source.fetch()
    assert source.base_url.endswith("/resolve/main")
    assert result.tier == "public" and len(result.records) >= 3 and "No key" in result.note
    assert len(seen) == len(BOARD_FILES)


async def test_llb_fetch_rejects_bad_payloads_and_http_errors():
    source = LocalLLMLeaderboardSource("https://example.test",
                                       transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(httpx.HTTPStatusError):
        await source.fetch()

    source = LocalLLMLeaderboardSource("https://example.test", transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"unexpected": []})))
    with pytest.raises(ValueError, match="rows array"):
        await source.fetch()


def eci_zip(rows, name="epoch_capabilities_index.csv"):
    header = "Model version,ECI Score,Release date,Organization,Country,Model accessibility,Display name\n"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, header + "\n".join(rows))
    return buf.getvalue()


def test_epoch_parses_eci_and_accessibility():
    data = eci_zip(["qwen3-8b,120,2026-01-01,Alibaba,China,Open weights (unrestricted),Qwen3 8B",
                    "gpt-x,160,2026-02-01,OpenAI,USA,API access,GPT X",
                    "broken,not-a-number,2026-02-01,X,Y,Z,Broken"])
    qwen, gpt = parse_zip(data, "2026-12-19")
    assert qwen.open_weights is True and gpt.open_weights is False
    assert qwen.metrics["epoch:eci"] == 0 and gpt.metrics["epoch:eci"] == 1


def test_epoch_rejects_zip_without_eci_table():
    with pytest.raises(ValueError):
        parse_zip(eci_zip(["a,1,x,y,z,w,v"], name="other.csv"), "2026-12-19")


async def test_epoch_source_downloads_zip():
    data = eci_zip(["m,100,2026-01-01,Org,US,Open weights,M"])
    source = EpochSource("https://example.test/benchmark_data.zip",
                         transport=httpx.MockTransport(lambda r: httpx.Response(200, content=data)))
    result = await source.fetch()
    assert result.records[0].raw["epoch:eci"] == 100.0
