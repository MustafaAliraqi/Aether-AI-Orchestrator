# Roadmap and implementation boundaries

## Available in this release
- Task type classification and simple dependency decomposition.
- Multi-objective cost-aware model scoring with explicit quality evidence.
- Ollama discovery and generation.
- OpenAI-compatible discovery, price metadata parsing, and generation.
- SQLite persistence for profiles and benchmark evidence.
- FastAPI endpoints, browser dashboard, CLI, Docker Compose, and initial tests.

## Next engineering milestones
1. Native benchmark adapters for Artificial Analysis, Hugging Face, LiveBench, SWE-bench, and other sources where stable documented access and redistribution terms permit.
2. A benchmark normalization layer with provenance, dates, sample counts, confidence intervals, model revisions, and task mappings.
3. A factuality/hallucination evaluation harness with calibrated task-specific datasets; leaderboard preference scores must not be used as hallucination measurements.
4. Stronger decomposition using a planner model, DAG scheduling, parallel independent tasks, and bounded context passing.
5. Retry and fallback policies with provider health scoring, circuit breakers, and idempotency.
6. Independent verification tools, including tests, code execution sandboxes, citations, and deterministic validators.
7. Local hardware-aware cost estimation, GPU memory fit checks, and throughput profiling.
8. Authentication, tenant isolation, encrypted secrets, rate limiting, audit logs, and production deployment hardening.

The current planner is deterministic and intentionally modest. The current catalog does not automatically scrape every benchmark source. Those capabilities must not be represented as complete until their adapters and tests exist.
