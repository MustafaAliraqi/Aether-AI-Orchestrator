# Quick start

## Install
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env

## Local inference
Install Ollama and pull a model:
ollama pull qwen2.5:7b
aether models
uvicorn aether.api:app --reload

## Hosted inference
Set AETHER_OPENAI_BASE_URL, AETHER_OPENAI_API_KEY, and AETHER_OPENAI_MODELS in .env. For OpenRouter the base URL is https://openrouter.ai/api/v1. Never commit API keys.

## API
GET /health
GET /v1/models
POST /v1/refresh
POST /v1/plan
POST /v1/run

Example request body: {"prompt":"Write a Python function and tests","budget_usd":0.05}

## Important
Model discovery only establishes that a provider exposes a model. It does not establish benchmark quality. Until quality evidence is loaded, the router correctly refuses to pretend it knows which model is best.
Run tests with pytest.

## Register benchmark evidence

The provider discovery endpoint does not claim a discovered model is capable. After obtaining comparable task-specific measurements from a trustworthy source or your own evaluation set, register a profile:

POST /v1/models

Example profile shape (replace the placeholders with measured values and attach provenance):
{
  "id": "ollama:qwen2.5:7b",
  "provider": "ollama",
  "model": "qwen2.5:7b",
  "source": "local",
  "capabilities": ["coding"],
  "quality": {"coding": 0.0},
  "hallucination_risk": null,
  "input_cost_per_million": null,
  "output_cost_per_million": null,
  "tokens_per_second": null,
  "evidence": [{"source": "YOUR_BENCHMARK_URL", "benchmark": "YOUR_TASK_SET", "samples": 0, "date": "YYYY-MM-DD"}]
}

The zero above is a placeholder, not a recommendation; do not register it as measured quality. Local profiles use zero API cost, not zero total cost. The SQLite catalog persists profiles across restarts and provider refreshes do not erase benchmark evidence.

## Import benchmark snapshots

Normalize external benchmark data into a JSON object containing a models array. Each model entry follows the ModelProfile schema and must include evidence provenance (source URL/name, benchmark, task, date, and sample count where available). Then run:

aether import-profiles ./your-normalized-benchmarks.json

This importer validates and persists profiles; it does not scrape or certify the source itself. Verify licensing, benchmark methodology, model revision, and score comparability before importing.
