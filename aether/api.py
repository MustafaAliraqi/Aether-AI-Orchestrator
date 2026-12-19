from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from aether.benchmarks import refresh_feeds, validate_evidence
from aether.catalog import catalog
from aether.config import settings
from aether.orchestrator import Orchestrator
from aether.providers import OllamaProvider, OpenAICompatibleProvider
from aether.registry import ProviderRegistry
from aether.schemas import ModelProfile, RunRequest

app = FastAPI(title="Aether AI Orchestrator", version="1.0.0")
local, hosted = OllamaProvider(), OpenAICompatibleProvider()
providers = {"ollama": local, "openai-compatible": hosted}
registry = ProviderRegistry([local, hosted], catalog)
engine = Orchestrator(catalog, providers)

@app.middleware("http")
async def protect_api(request: Request, call_next):
    if settings.api_key and request.url.path.startswith("/v1/"):
        supplied = request.headers.get("x-api-key", "")
        if supplied != settings.api_key:
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
    return await call_next(request)

@app.on_event("startup")
async def startup():
    await registry.refresh()
    if settings.configured_benchmark_feeds:
        await refresh_feeds(settings.configured_benchmark_feeds, catalog)

@app.get("/health")
async def health():
    return {"status": "ok", "models": len(catalog.all())}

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
    found = await registry.refresh()
    feeds = await refresh_feeds(settings.configured_benchmark_feeds, catalog) if settings.configured_benchmark_feeds else {"feeds": []}
    return {"discovered": len(found), "benchmark_feeds": feeds}

@app.post("/v1/plan")
async def plan(payload: RunRequest):
    await registry.refresh()
    return engine.plan(payload.prompt, payload.allow_local, payload.allow_hosted).model_dump()

@app.post("/v1/run")
async def run(payload: RunRequest):
    await registry.refresh()
    try:
        return {"results": [x.model_dump() for x in await engine.run(payload)]}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

app.mount("/", StaticFiles(directory="web", html=True), name="web")
