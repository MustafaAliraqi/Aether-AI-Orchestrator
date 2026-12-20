import asyncio
import hmac
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from aether.benchmarks import refresh_feeds, validate_evidence
from aether.catalog import ModelCatalog, default_catalog
from aether.config import PLACEHOLDER_KEY, settings
from aether.intelligence import build_sources, refresh_sources, source_statuses
from aether.orchestrator import Orchestrator
from aether.providers import OllamaProvider, OpenAICompatibleProvider
from aether.registry import ProviderRegistry
from aether.schemas import ModelProfile, RunRequest
from aether.scoring import DIFFICULTY_FACTOR, SelectionPolicy
from aether.taxonomy import DIRECT, GENERAL_METRICS

log = logging.getLogger("aether.api")
MAX_JOBS = 50


class RefreshSources(BaseModel):
    force: bool = False


def _static_dir() -> Path | None:
    for candidate in (Path.cwd() / "web", Path(__file__).resolve().parent.parent / "web"):
        if candidate.is_dir():
            return candidate
    return None


def create_app(catalog: ModelCatalog | None = None, providers: dict | None = None,
               sources: list | None = None) -> FastAPI:
    catalog = catalog or default_catalog()
    if providers is None:
        providers = {"ollama": OllamaProvider(), "openai-compatible": OpenAICompatibleProvider()}
    sources = build_sources() if sources is None else sources
    registry = ProviderRegistry(list(providers.values()), catalog, sources)
    engine = Orchestrator(catalog, providers)
    jobs: dict[str, dict] = {}
    background: set[asyncio.Task] = set()
    discovery = {"at": 0.0}

    async def discover(force: bool = False) -> int:
        if force or time.monotonic() - discovery["at"] > 30:
            discovery["at"] = time.monotonic()
            return len(await registry.refresh())
        return 0

    async def source_loop():
        while True:
            try:
                await refresh_sources(catalog, sources)
            except Exception:  # noqa: BLE001
                log.exception("benchmark source refresh failed")
            await asyncio.sleep(3600)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.api_key == PLACEHOLDER_KEY:
            log.warning("AETHER_API_KEY is the .env.example placeholder; API authentication is OFF.")
        await discover(force=True)
        if settings.configured_benchmark_feeds:
            await refresh_feeds(settings.configured_benchmark_feeds, catalog)
        task = asyncio.create_task(source_loop())
        yield
        task.cancel()

    app = FastAPI(title="Aether AI Orchestrator", version="2.0.0", lifespan=lifespan)

    async def protect_api(request: Request, call_next):
        key = settings.effective_api_key
        if (key and request.url.path.startswith("/v1/")
                and not hmac.compare_digest(request.headers.get("x-api-key", ""), key)):
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
        return await call_next(request)

    app.add_middleware(BaseHTTPMiddleware, dispatch=protect_api)
    # Added last = outermost, so CORS preflights and 401s carry CORS headers (needed by the apps).
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["*"],
                       allow_headers=["*"], max_age=600)

    @app.get("/health")
    async def health():
        return {"status": "ok", "models": len(catalog.all()), "auth": bool(settings.effective_api_key)}

    @app.get("/v1/models")
    async def models():
        return [m.model_dump() for m in catalog.all()]

    @app.post("/v1/models")
    async def register_model(profile: ModelProfile):
        try:
            validate_evidence(profile)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        catalog.upsert(profile)
        return {"registered": profile.id}

    @app.post("/v1/refresh")
    async def refresh():
        found = await discover(force=True)
        feeds = (await refresh_feeds(settings.configured_benchmark_feeds, catalog)
                 if settings.configured_benchmark_feeds else {"feeds": []})
        return {"discovered": found, "benchmark_feeds": feeds}

    @app.get("/v1/sources")
    async def sources_status():
        return {"sources": source_statuses(catalog, sources),
                "rated_models": sum(1 for m in catalog.all() if m.quality),
                "total_models": len(catalog.all())}

    @app.post("/v1/sources/refresh")
    async def sources_refresh(payload: RefreshSources | None = None):
        await discover()
        statuses = await refresh_sources(catalog, sources, force=bool(payload and payload.force))
        return {"sources": statuses, "rated_models": sum(1 for m in catalog.all() if m.quality),
                "total_models": len(catalog.all())}

    @app.get("/v1/policy")
    async def policy():
        p = SelectionPolicy.from_settings()
        return {"policy": p.__dict__, "difficulty_factor": DIFFICULTY_FACTOR,
                "evidence_map": {k.value: v for k, v in DIRECT.items()}, "proxy_metrics": GENERAL_METRICS,
                "max_parallel_tasks": settings.max_parallel_tasks}

    @app.post("/v1/plan")
    async def plan(payload: RunRequest):
        await discover()
        return (await engine.plan(payload)).model_dump()

    @app.post("/v1/run")
    async def run(payload: RunRequest):
        await discover()
        try:
            return {"results": [x.model_dump() for x in await engine.run(payload)]}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/v1/jobs")
    async def start_job(payload: RunRequest):
        await discover()
        job_id = uuid.uuid4().hex[:12]
        job = {"id": job_id, "status": "planning", "plan": None, "statuses": {}, "results": [],
               "error": None, "created": time.time()}
        jobs[job_id] = job
        for old in sorted(jobs, key=lambda k: jobs[k]["created"])[:-MAX_JOBS]:
            jobs.pop(old, None)

        def on_update(event: dict):
            job["status"] = "running"
            job["plan"] = event["plan"].model_dump()
            job["statuses"][event["task_id"]] = event["status"]
            job["results"] = [r.model_dump() for r in event["results"].values()]

        async def runner():
            try:
                results = await engine.run(payload, on_update=on_update)
                job["results"] = [r.model_dump() for r in results]
                job["status"] = "done"
            except Exception as exc:  # noqa: BLE001
                job["status"], job["error"] = "error", f"{type(exc).__name__}: {exc}"

        task = asyncio.create_task(runner())
        background.add(task)
        task.add_done_callback(background.discard)
        return {"id": job_id}

    @app.get("/v1/jobs/{job_id}")
    async def get_job(job_id: str):
        if job_id not in jobs:
            raise HTTPException(status_code=404, detail="Unknown job")
        return jobs[job_id]

    static = _static_dir()
    if static:
        app.mount("/", StaticFiles(directory=str(static), html=True), name="web")
    return app


app = create_app()
