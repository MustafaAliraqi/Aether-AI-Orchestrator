# Model intelligence sources

| Source | Signal | Integration state |
|---|---|---|
| Artificial Analysis | Intelligence, speed, latency, price | Reference; API/import adapter not yet implemented |
| Epoch AI | Research and capability context | Reference, not live inference pricing |
| Hugging Face Hub | Model cards, licenses, weights | Adapter planned |
| LiveBench | Task-specific evaluations | Import planned |
| SWE-bench | Software engineering performance | Coding evidence source |
| LMSYS Arena | Human preference | Preference only, not factuality ground truth |
| OpenRouter | Model availability and pricing | OpenAI-compatible inference supported; price ingestion pending |
| Ollama | Local installed models | Live discovery implemented |

## Evidence requirements
Record source, timestamp, benchmark/task, model identifier and revision, sample count, score, and license. Unknown values stay unknown. Refresh provider prices and availability and display data age. Calibrate general public benchmarks with a small evaluation set matching the actual workload.
