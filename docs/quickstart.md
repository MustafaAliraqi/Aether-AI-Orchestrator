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
