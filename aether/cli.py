import asyncio
import json

import typer
from rich import print

from aether.catalog import default_catalog
from aether.config import settings
from aether.intelligence import build_sources, refresh_sources, source_statuses
from aether.orchestrator import Orchestrator
from aether.providers import OllamaProvider, OpenAICompatibleProvider
from aether.registry import ProviderRegistry
from aether.schemas import RunRequest

app = typer.Typer(help="Aether AI Orchestrator")


def build():
    catalog = default_catalog()
    providers = {"ollama": OllamaProvider(), "openai-compatible": OpenAICompatibleProvider()}
    sources = build_sources()
    return catalog, sources, ProviderRegistry(list(providers.values()), catalog, sources), \
        Orchestrator(catalog, providers)


@app.command()
def serve(host: str = typer.Option(None), port: int = typer.Option(None)):
    """Start the API and the web GUI."""
    import uvicorn
    uvicorn.run("aether.api:app", host=host or settings.host, port=port or settings.port)


@app.command()
def models():
    _, _, registry, _ = build()
    for m in asyncio.run(registry.refresh()):
        print(f"[green]{m.id}[/green] {m.source.value}")


@app.command("refresh-sources")
def refresh_sources_command(force: bool = False):
    """Fetch benchmark data (Local LLM Leaderboard, Epoch AI; no key needed) and join it to your models."""
    catalog, sources, registry, _ = build()
    asyncio.run(registry.refresh())
    for s in asyncio.run(refresh_sources(catalog, sources, force=force)):
        state = "ok" if s.get("ok") else ("not configured" if not s["configured"] else s.get("error"))
        print(f"{s['label']}: {state} ({s.get('records', 0)} records, {s.get('matched_models', 0)} matched)")


@app.command("sources")
def sources_command():
    catalog, sources, _, _ = build()
    print(json.dumps(source_statuses(catalog, sources), indent=2, ensure_ascii=False))


@app.command()
def plan(prompt: str, access: str = "open_free"):
    _, _, registry, engine = build()
    asyncio.run(registry.refresh())
    result = asyncio.run(engine.plan(RunRequest(prompt=prompt, access=access)))
    print(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))


@app.command()
def run(prompt: str, budget: float = typer.Option(None), access: str = "open_free"):
    _, _, registry, engine = build()
    asyncio.run(registry.refresh())
    for r in asyncio.run(engine.run(RunRequest(prompt=prompt, budget_usd=budget, access=access))):
        print(f"\n[bold]{r.task_id} {r.status}[/bold] {r.model_id or ''}\n{r.output or r.error or ''}")


@app.command("import-profiles")
def import_profiles_command(path: str):
    """Import benchmark-backed model profiles from normalized JSON."""
    from aether.importers import import_profiles
    count = import_profiles(path, default_catalog())
    print(f"[green]Imported {count} evidence-backed model profiles.[/green]")
