from fastapi import FastAPI, HTTPException\nfrom fastapi.staticfiles import StaticFiles
from aether.catalog import catalog
from aether.orchestrator import Orchestrator
from aether.providers import OllamaProvider, OpenAICompatibleProvider
from aether.registry import ProviderRegistry
from aether.schemas import ModelProfile, RunRequest

app = FastAPI(title="Aether AI Orchestrator", version="0.1.0")
local, hosted = OllamaProvider(), OpenAICompatibleProvider()
providers = {"ollama": local, "openai-compatible": hosted}
registry = ProviderRegistry([local, hosted], catalog)
engine = Orchestrator(catalog, providers)

@app.on_event("startup")
async def startup():
    await registry.refresh()

@app.get("/health")
async def health():
    return {"status": "ok", "models": len(catalog.all())}

@app.get("/v1/models")
async def models():
    return [m.model_dump() for m in catalog.all()]

@app.post("/v1/models")
async def register_model(profile: ModelProfile):
    """Register a model with externally verified benchmark and pricing evidence."""
    catalog.upsert(profile)
    return {"registered": profile.id}

@app.post("/v1/refresh")
async def refresh():
    found = await registry.refresh()
    return {"discovered": len(found)}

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
\napp.mount("/", StaticFiles(directory="web", html=True), name="web")\n