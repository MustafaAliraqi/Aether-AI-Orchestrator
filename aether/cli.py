import asyncio
import json
import typer
from rich import print
from aether.catalog import catalog
from aether.orchestrator import Orchestrator
from aether.providers import OllamaProvider, OpenAICompatibleProvider
from aether.registry import ProviderRegistry
from aether.schemas import RunRequest
app = typer.Typer(help="Aether AI Orchestrator")
def build():
    local, hosted = OllamaProvider(), OpenAICompatibleProvider()
    providers = {"ollama": local, "openai-compatible": hosted}
    return ProviderRegistry([local, hosted], catalog), Orchestrator(catalog, providers)
@app.command()
def models():
    registry, _ = build()
    for m in asyncio.run(registry.refresh()): print(f"[green]{m.id}[/green] {m.source.value}")
@app.command()
def plan(prompt: str):
    registry, engine = build()
    asyncio.run(registry.refresh())
    print(json.dumps(engine.plan(prompt).model_dump(), indent=2, ensure_ascii=False))
@app.command()
def run(prompt: str, budget: float = typer.Option(None)):
    registry, engine = build()
    asyncio.run(registry.refresh())
    for r in asyncio.run(engine.run(RunRequest(prompt=prompt, budget_usd=budget))):
        print(f"\n[bold]{r.status}[/bold] {r.model_id or ''}\n{r.output}")

@app.command("import-profiles")
def import_profiles_command(path: str):
    """Import benchmark-backed model profiles from normalized JSON."""
    from aether.importers import import_profiles
    count = import_profiles(path, catalog)
    print(f"[green]Imported {count} evidence-backed model profiles.[/green]")
