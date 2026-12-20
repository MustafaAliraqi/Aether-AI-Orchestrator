import io
import zipfile

import httpx
import pytest

from aether.sources import ArtificialAnalysisSource, EpochSource
from aether.sources.artificial_analysis import parse_models
from aether.sources.epoch import parse_zip


def aa_item(name, index, **extra):
    return {"id": name, "name": name, "slug": name.lower(), "model_creator": {"name": "Lab"},
            "evaluations": {"artificial_analysis_intelligence_index": index,
                            "artificial_analysis_coding_index": None, **extra.pop("evals", {})},
            "pricing": {"price_1m_input_tokens": 1.0, "price_1m_output_tokens": 2.0},
            "performance_v3": {"mean_output_tokens_per_second": 80.0}, **extra}


def test_parse_free_shape_keeps_unknowns_unknown():
    records = parse_models([aa_item("A", 20), aa_item("B", 60)], "2026-12-19")
    a, b = records
    assert a.metrics["aa:intelligence_index"] == 0 and b.metrics["aa:intelligence_index"] == 1
    assert "aa:coding_index" not in a.raw  # null stays absent, never zero
    assert a.hallucination_risk is None and a.open_weights is None
    assert a.tokens_per_second == 80.0 and a.input_cost_per_million == 1.0


def test_parse_pro_shape_reads_hallucination_open_weights_and_aliases():
    item = aa_item("GLM", 32, evals={"aa_omniscience_non_hallucination_rate": 0.611, "gpqa_diamond": 0.9},
                   licensing={"is_open_weights": True}, openrouter_api_id="z-ai/glm-5.3",
                   huggingface_url="https://huggingface.co/zai-org/GLM-5.3")
    (rec,) = parse_models([item], "2026-12-19")
    assert rec.hallucination_risk == pytest.approx(0.389)
    assert rec.open_weights is True
    assert {"z-ai/glm-5.3", "zai-org/GLM-5.3"} <= set(rec.aliases)
    assert "aa:gpqa_diamond" in rec.raw


async def test_aa_falls_back_to_free_endpoint_and_paginates():
    seen = []

    def handler(request: httpx.Request):
        seen.append((request.url.path, request.url.params.get("page")))
        assert request.headers["x-api-key"] == "k"
        if request.url.path.endswith("/free"):
            page = int(request.url.params["page"])
            return httpx.Response(200, json={"tier": "free", "data": [aa_item(f"M{page}", 10 * page)],
                                             "pagination": {"has_more": page < 2}})
        return httpx.Response(403, json={"error": "pro only"})

    source = ArtificialAnalysisSource("k", transport=httpx.MockTransport(handler))
    result = await source.fetch()
    assert result.tier == "free" and len(result.records) == 2 and "proxy" in result.note
    assert seen[0][0] == "/api/v2/language/models"


async def test_aa_reports_rate_limit_and_bad_key():
    source = ArtificialAnalysisSource("k", transport=httpx.MockTransport(
        lambda r: httpx.Response(429, headers={"Retry-After": "60"})))
    with pytest.raises(RuntimeError, match="rate limit"):
        await source.fetch()
    source = ArtificialAnalysisSource("k", transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    with pytest.raises(PermissionError):
        await source.fetch()
    with pytest.raises(PermissionError):
        await ArtificialAnalysisSource("").fetch()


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
