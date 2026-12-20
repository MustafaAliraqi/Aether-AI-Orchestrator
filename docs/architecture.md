# Architecture

## Pipeline
1. **Evidence** (`aether/sources`, `intelligence.py`): Artificial Analysis and Epoch AI records are fetched, cached, joined to
   the models you can actually run (Ollama, OpenRouter/OpenAI-compatible) and turned into per-task quality
   (`taxonomy.py`). Provider prices and availability stay separate from benchmark evidence.
2. **Planner agent** (`planner.py`): an evidence-selected model returns a JSON task DAG (kind, difficulty, dependencies,
   hallucination caps). Output is validated (unique ids, known dependencies, acyclic, ≤ 8 tasks). Any failure falls back to a
   deterministic line-based planner and the plan says so.
3. **Selection** (`scoring.py`), per task:
   - hard filters: availability, access policy (open-weight/free vs any), task evidence, known price, quality floor, latency cap, hallucination cap;
   - direct evidence beats proxy evidence; proxy use is flagged;
   - **performance band**: models within `tolerance` of the best quality are equivalent. Tolerance is
     `AETHER_QUALITY_REGRET_TOLERANCE` × 1 (hard), × 2 (medium), × 4 (easy);
   - inside the band the cheaper model wins; reliability (1 − hallucination risk), speed and quality trade off with weights
     (default cost 0.45, reliability 0.25, quality 0.20, speed 0.10). Unknown hallucination/speed get a neutral prior and are flagged.
4. **Execution** (`orchestrator.py`, `agents.py`): the DAG runs with bounded parallelism (`AETHER_MAX_PARALLEL_TASKS`).
   Each task gets a role prompt and the (truncated) outputs of its dependencies. On failure or empty output the next-ranked
   candidate is tried. Dependents of failed tasks are *skipped*, never run on missing context. Cost is computed from reported
   token usage when the provider returns it, otherwise estimated (and marked).
5. **API / apps**: FastAPI (`/v1/plan`, `/v1/jobs`, `/v1/sources`, …), one responsive GUI shared by web/PWA, Capacitor and Tauri.

## Honest boundaries
- Task evidence for coding/math/research needs an Artificial Analysis **Pro** key; otherwise it is a proxy.
- Verification checks output structure only; it does not establish factual correctness.
- The desktop/mobile apps are clients of an Aether server (they do not bundle Python). Run it with Docker or `aether serve`.
