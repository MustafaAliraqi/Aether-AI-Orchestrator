# Aether AI Orchestrator

**Adaptive, cost-aware routing for open-weight, hosted, and local AI models.**

Aether decomposes a request into typed tasks, scores candidate models against task-specific quality, reliability, latency, cost, availability, and privacy constraints, then executes the dependency graph with fallbacks and verification hooks.

## What is implemented
- Multi-objective model selection with a configurable quality-regret threshold: do not pay materially more for a marginal score gain.
- Task taxonomy and dependency-aware planning.
- Provider abstraction with OpenAI-compatible endpoints and Ollama local discovery/generation.
- Catalog seeded from configuration and refreshable from provider metadata; benchmark evidence is kept separate from provider claims.
- Budget-aware execution, retries, fallback routing, run telemetry, and optional independent verification.
- FastAPI service with a browser dashboard, CLI, Docker Compose, SQLite-persisted model evidence, tests, and deployment documentation.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
aether models
aether plan "Research and summarize recent papers about retrieval augmented generation"
uvicorn aether.api:app --reload
```

For local models, install Ollama and pull a model, then set `AETHER_OLLAMA_URL=http://localhost:11434`.
For hosted inference, configure an OpenAI-compatible endpoint and API key. Aether does not require a paid provider.

## API
- `GET /` — browser dashboard
- `GET /health`
- `GET /v1/models` / `POST /v1/models` — inspect and register benchmark-backed profiles
- `POST /v1/plan`
- `POST /v1/run`

See [docs/quickstart.md](docs/quickstart.md), [docs/architecture.md](docs/architecture.md), and [docs/data-sources.md](docs/data-sources.md).

## Important benchmark policy
Leaderboard scores are not interchangeable and do not directly measure hallucination. Aether records source, date, task category, sample size (when available), and evidence confidence. Unknown hallucination risk is marked unknown, not fabricated. Live prices and model availability must be refreshed from provider APIs; stale snapshots are never presented as live.

## Security
Never commit provider keys. Local-only mode is supported. Treat task content and model output as untrusted input. Production deployments should add authentication, tenant isolation, secret management, and network egress controls.

## License
MIT. See [LICENSE](LICENSE).
