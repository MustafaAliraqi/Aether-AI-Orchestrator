# Aether AI Orchestrator

**Evidence-aware, cost-conscious routing across local, open-weight, free-tier and hosted AI models.**

Aether classifies requests, creates dependent subtasks, selects evidence-backed models, routes inference through Ollama or OpenAI-compatible APIs, applies budget limits, retries eligible fallbacks and records structured results.

## Applications
One responsive GUI powers browser/PWA, Android (Capacitor debug APK), iOS (Capacitor simulator build; physical-device install requires Apple signing), and Windows/macOS/Linux desktop (Tauri). See [application build guide](docs/apps.md).

## Core capabilities
- Task-specific evidence-gated model selection with quality-regret-aware cost policy.
- Local Ollama and hosted OpenAI-compatible inference.
- Model discovery, provider pricing metadata and SQLite catalog.
- Normalized benchmark profile import and trusted JSON feed ingestion.
- Budget checks, bounded retries/fallbacks and basic output hygiene checks.
- FastAPI service, CLI, GUI, Docker Compose and automated build workflows.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Set a private AETHER_API_KEY and configure provider settings.
uvicorn aether.api:app --reload
```
Open http://localhost:8000. Configure Ollama locally or set `AETHER_OPENAI_BASE_URL` and `AETHER_OPENAI_API_KEY` for hosted inference.

## CLI
```bash
aether models
aether plan "Implement and test a Python package"
aether run "Summarize the supplied research notes" --budget 0.10
aether import-profiles benchmark-profiles.json
```

## API
`GET /health`, `GET /v1/models`, `POST /v1/models`, `POST /v1/refresh`, `POST /v1/plan`, `POST /v1/run`. When configured, send `x-api-key` on /v1 routes.

## Benchmark integrity
Provider lists and provider prices are not independent quality benchmarks. Models need task-specific quality evidence before selection. Evidence must include `source`, `benchmark`, `observed_at` and `task`. Trusted normalized feeds can be configured with `AETHER_BENCHMARK_FEED_URLS`. Native scrapers for Artificial Analysis, Epoch AI, LiveBench and SWE-bench are not included; no hallucination rates or leaderboard values are fabricated.

## Known operational boundaries
Execution is sequential. Basic verification checks output structure and placeholders, not factual correctness. Local estimates omit electricity and hardware depreciation. Add tenant isolation, TLS, rate limits and monitoring before public multi-user deployment.

See [architecture](docs/architecture.md), [deployment](docs/production-deployment.md), [benchmark schema](docs/benchmark-feed-schema.json), [apps](docs/apps.md) and [security](SECURITY.md).
