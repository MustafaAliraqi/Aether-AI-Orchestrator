import time

from conftest import FakeProvider, make_model
from fastapi.testclient import TestClient

from aether.api import create_app
from aether.catalog import ModelCatalog
from aether.config import settings


def client_for(tmp_path, models=None):
    models = models if models is not None else [make_model("m", .9, .1)]
    provider = FakeProvider(models, {"m": "answer"})
    app = create_app(ModelCatalog(str(tmp_path / "c.sqlite3")), {"fake": provider}, sources=[])
    return TestClient(app)


def test_cors_preflight_for_app_origins_and_blocked_unknown_origin(tmp_path):
    with client_for(tmp_path) as client:
        ok = client.options("/v1/plan", headers={"Origin": "tauri://localhost",
                                                 "Access-Control-Request-Method": "POST",
                                                 "Access-Control-Request-Headers": "x-api-key,content-type"})
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "tauri://localhost"
        bad = client.options("/v1/plan", headers={"Origin": "https://evil.example",
                                                  "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in bad.headers


def test_api_key_is_enforced_with_cors_headers_on_401(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")
    with client_for(tmp_path) as client:
        assert client.get("/health").status_code == 200
        r = client.get("/v1/models", headers={"Origin": "capacitor://localhost"})
        assert r.status_code == 401 and r.headers["access-control-allow-origin"] == "capacitor://localhost"
        assert client.get("/v1/models", headers={"x-api-key": "s3cret"}).status_code == 200


def test_placeholder_key_does_not_enable_auth(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "replace-with-a-long-random-secret")
    with client_for(tmp_path) as client:
        assert client.get("/v1/models").status_code == 200


def test_plan_run_job_and_sources_endpoints(tmp_path):
    with client_for(tmp_path) as client:
        body = {"prompt": "write code", "use_llm_planner": False}
        plan = client.post("/v1/plan", json=body).json()
        assert plan["assignments"]["task-1"]["model_id"] == "m" and plan["planner"] == "heuristic"
        job_id = client.post("/v1/jobs", json={**body, "plan": plan}).json()["id"]
        for _ in range(100):
            job = client.get(f"/v1/jobs/{job_id}").json()
            if job["status"] in ("done", "error"):
                break
            time.sleep(0.05)
        assert job["status"] == "done" and job["results"][0]["output"] == "answer"
        assert client.get("/v1/jobs/nope").status_code == 404
        sources = client.get("/v1/sources").json()
        assert {s["source"] for s in sources["sources"]} == {"local_llm_leaderboard", "epoch"}
        assert sources["total_models"] == 1
        assert client.get("/v1/policy").json()["policy"]["tolerance"] == settings.quality_regret_tolerance
        sync = client.post("/v1/run", json=body).json()
        assert sync["results"][0]["status"] == "completed"
        over = client.post("/v1/run", json={**body, "budget_usd": 1e-12})
        assert over.status_code in (200, 422)
