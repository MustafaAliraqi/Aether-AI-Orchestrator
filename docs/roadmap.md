# Roadmap

## Done
- Local LLM Leaderboard (keyless public JSON: DeepSWE, Terminal-Bench 2.1/4.1, PLE) and Epoch AI ingestion with caching, attribution and provenance.
- Task taxonomy → per-task quality with direct/proxy evidence; conservative name matching.
- Planner agent producing a validated dependency DAG, deterministic fallback.
- Selection policy: performance band, difficulty-aware tolerance, cost/hallucination/speed trade-off, open/free access filter.
- Parallel DAG execution, fallbacks, skip-on-failure, token-based cost, job API with live progress.
- GUI: plan stages, per-task reasons and alternatives, evidence page, Arabic/English, first-run server setup; CORS for the apps.

## Next
1. Parse Epoch's per-benchmark files (SWE-bench Verified, FrontierMath, GPQA) and add more free keyless leaderboards for direct math/research evidence.
2. Hallucination evidence without paid keys: Vectara HHEM leaderboard import.
3. Calibration harness: a small local eval set per task kind to re-rank models on *your* workload.
4. Hardware-aware local cost and speed (GPU memory fit, measured tok/s).
5. Bundled backend in the desktop app (Tauri sidecar) so it works without a separate server.
6. Authentication hardening, rate limits, tenant isolation for shared deployments.
