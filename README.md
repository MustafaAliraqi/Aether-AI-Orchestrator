# Aether AI Orchestrator

**Cost-aware orchestration across local, open-weight, free-tier and hosted AI models.**

Aether classifies work, decomposes multi-line requests into dependent tasks, selects evidence-backed models, routes inference to Ollama or an OpenAI-compatible provider, enforces estimated budgets, retries eligible fallbacks and records structured results.

## Included
- Evidence-gated model selection with quality-regret-aware cost optimization.
- Task taxonomy, dependency-aware execution and local/hosted routing.
- Ollama discovery and local inference; OpenAI-compatible hosted inference and provider pricing metadata.
- SQLite model catalog with benchmark evidence preserved across provider refreshes.
- Normalized benchmark JSON import and configurable HTTPS benchmark feeds.
- Optional API-key protection, retry/fallback routing, basic output hygiene checks and budget checks.
- FastAPI API, browser dashboard, CLI, Docker Compose, CI and tests.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Configure provider settings and replace AETHER_API_KEY with a private random secret.
uvicorn aether.api:app --reload
```
Dashboard: http://localhost:8000

For local inference, install Ollama, pull a model, and set `AETHER_OLLAMA_URL`.
For hosted inference, set `AETHER_OPENAI_BASE_URL` and `AETHER_OPENAI_API_KEY`.
The API accepts `x-api-key` when `AETHER_API_KEY` is configured.

## Commands
```bash
aether models
aether plan "Implement and test a Python package"
aether run "Summarize the supplied research notes" --budget 0.10
aether import-profiles benchmark-profiles.json
```

## API
- `GET /health`
- `GET /v1/models`
- `POST /v1/models`
- `POST /v1/refresh`
- `POST /v1/plan`
- `POST /v1/run`

## Benchmark integrity
Provider model lists and provider prices are not benchmark quality. A model is not eligible until it has task-specific quality evidence. Each evidence record must identify `source`, `benchmark`, `observed_at`, and `task`. Configure `AETHER_BENCHMARK_FEED_URLS` with trusted normalized JSON feeds; the project does not pretend that scraping Artificial Analysis, Epoch AI, LiveBench or SWE-bench pages is already implemented. Their metrics are not interchangeable, and no hallucination rate is inferred from unrelated leaderboards. Unknown measurements remain unknown.

## Operational limits
Fallback is bounded by configured attempts and does not exceed the selected candidate's estimated cost. The verification option checks output structure and placeholders only; it does not establish factual correctness. Task execution is currently sequential. Local inference has no API-token charge in estimates, but electricity and hardware depreciation are not modeled. Add tenant isolation, reverse-proxy authentication, rate limits and monitoring before multi-user public deployment.

See [architecture](docs/architecture.md), [deployment](docs/production-deployment.md), [benchmark feed schema](docs/benchmark-feed-schema.json), and [security](SECURITY.md).

MIT License.
