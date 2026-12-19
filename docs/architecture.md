# Architecture

## Execution pipeline
1. Intake and task decomposition.
2. Evidence-aware model catalog.
3. Constraint filtering: task quality floor, latency, privacy, availability, budget.
4. Multi-objective scoring and cost-aware near-tie selection.
5. Dispatch to local Ollama or an OpenAI-compatible hosted endpoint.
6. Capture results, latency, estimated cost, and failures.

## Selection policy
The current scoring baseline weights task quality 55%, reliability 20%, speed 15%, and cost efficiency 10%. A candidate within the configured quality-regret tolerance of the highest-quality candidate may win on lower cost. Every candidate must pass the task minimum-quality threshold first.

Missing task-quality evidence excludes a model. Missing hallucination measurements are marked unknown and receive a conservative prior; they are never reported as measured. Local inference has zero API-token cost here, but electricity, hardware depreciation, and opportunity cost are not yet priced.

## Data integrity
Keep provider availability, provider-reported prices, independent benchmark scores, and runtime telemetry as separate evidence types. Each benchmark record should include source URL, date, benchmark, task category, model revision, sample size, and methodology. Scores from incomparable leaderboards must not be collapsed into one universal rank.
