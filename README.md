# Aether AI Orchestrator

**Give it a job. A planner agent splits it into tasks, and for every task Aether picks the best *open-weight or free*
model by evidence — performance, price, low hallucination and speed — then runs the tasks in parallel.**

`نظرة سريعة:` تكتب المهمة، وكيل التخطيط يقسّمها لمهام، ولكل مهمة يختار Aether أنسب نموذج مفتوح أو مجاني
اعتماداً على بيانات Artificial Analysis وEpoch AI، وإذا كان نموذج أعلى بقليل لكنه أغلى يختار الأرخص. يشتغل محلياً (Ollama)
أو عبر مزوّدين (OpenRouter) أو هجين، مع تطبيقات ويب وأندرويد وiOS وسطح المكتب.

## How a model is chosen
1. Evidence from Artificial Analysis and Epoch AI is joined to the models you can run (Ollama, OpenRouter-compatible).
2. Per task: filter (open/free, evidence, price, latency, hallucination cap) → keep models within a **performance band** of the
   best (tight for hard tasks, wide for easy ones) → **cheapest wins inside the band**, with hallucination risk and speed as
   tie-breakers. Every plan shows the reasons, the alternatives, and whether the evidence is direct or only a proxy.
3. Independent tasks run in parallel; a failed task falls back to the next candidate and its dependents are skipped, not guessed.

Details: [architecture](docs/architecture.md) · [data sources and licensing](docs/data-sources.md) · [roadmap](docs/roadmap.md).

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env        # add AETHER_AA_API_KEY (free key) and your provider settings
aether serve                # or: uvicorn aether.api:app, or: docker compose up
```
Open http://localhost:8000. Local models: install [Ollama](https://ollama.com) and pull a few. Hosted: set
`AETHER_OPENAI_BASE_URL` / `AETHER_OPENAI_API_KEY` (e.g. OpenRouter). Then press **Evidence → Refresh**.

## Applications
One GUI (English/Arabic) for browser/PWA, Android (Capacitor), iOS (Capacitor) and Windows/macOS/Linux (Tauri).
The apps connect to your Aether server (set its URL on first launch). See [apps](docs/apps.md).

## CLI and API
```bash
aether refresh-sources                 # fetch Artificial Analysis + Epoch data
aether plan "Research X, then write a summary and a Python script"
aether run "..." --budget 0.10 --access open_free
```
`GET /health` · `GET /v1/models` · `GET /v1/sources` · `POST /v1/sources/refresh` · `GET /v1/policy` · `POST /v1/plan` ·
`POST /v1/run` · `POST /v1/jobs` + `GET /v1/jobs/{id}` (live progress). Send `x-api-key` when `AETHER_API_KEY` is set.

## Honest limits
- Without an Artificial Analysis **Pro** key, task evidence for coding/math/research is a proxy (the general index), and
  hallucination rates are unknown; plans say so. AA no longer publishes a coding or agentic index.
- Verification checks structure, not facts. Local cost counts tokens only, not electricity or hardware.
- Data credit: Artificial Analysis (artificialanalysis.ai; Free keys are internal use only) and Epoch AI (CC BY 4.0).

Security: [SECURITY.md](SECURITY.md). Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
