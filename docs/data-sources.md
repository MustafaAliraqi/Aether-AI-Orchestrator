# Where the model intelligence comes from

Aether never invents scores. Every number in a plan traces back to a source, a metric and a date
(see the *Evidence* entries on each model: `GET /v1/models`).

| Source | What Aether reads | Access | Status |
|---|---|---|---|
| **Artificial Analysis** | Intelligence Index, six capability indexes, price, speed (Free). Pro adds per-benchmark scores (GPQA, HLE, SciCode, Terminal-Bench, FrontierCode…), hallucination rate (AA-Omniscience) and the open-weights flag | `AETHER_AA_API_KEY`; Free 100 req/day, Pro 500 | Implemented, both tiers (auto-detected) |
| **Epoch AI** | Epoch Capabilities Index and model accessibility (open weights vs API) from `benchmark_data.zip` | No key, CC BY 4.0 | Implemented (ECI only) |
| OpenRouter / any OpenAI-compatible endpoint | Live model list, per-token prices, free (`$0`) models | Your endpoint | Implemented (the price that wins) |
| Ollama | Locally installed models | Local | Implemented |
| Trusted JSON feeds | Anything you normalise yourself (`docs/benchmark-feed-schema.json`) | URL | Implemented |
| Vectara HHEM, LiveBench, SWE-bench, LMArena | Hallucination / task-specific / preference | — | Not implemented |

## Rules that follow from the sources
- **Free Artificial Analysis keys cannot see hallucination rates or open-weights flags**, and AA no longer
  publishes a coding or agentic index. On the Free tier most task kinds therefore use *proxy* evidence
  (the general index). Plans mark this, and direct evidence always beats proxy evidence when any candidate has it.
- Epoch's accessibility column is what marks most models as open-weight when AA Free is used.
- **Prices**: your provider's live price wins. A benchmark-site price is only a *reference* (flagged) for models
  your endpoint lists without pricing. Local models cost no tokens; electricity/hardware are not priced.
- Names are joined conservatively (identical version and size tokens, or exact OpenRouter/Hugging Face ids).
  If several variants match one model (e.g. reasoning and non-reasoning) the **lowest** score is used.
- Each source's metrics are min–max normalised *within that source*. Different benchmarks are never merged into
  one universal rank; `aether/taxonomy.py` decides which metrics count as evidence for which task kind.
- Refreshes are cached for `AETHER_SOURCE_TTL_HOURS` (default 24) to respect rate limits. A failed refresh keeps the
  previous data and shows the error on the Evidence page.

## Licensing you must respect
- Artificial Analysis requires visible attribution (the GUI footer does this). Free keys are **internal use only**:
  do not redistribute their data or expose it as a public service.
- Epoch AI data is CC BY 4.0: credit Epoch AI. Benchmark data it republishes from others keeps its own license.
- The Epoch download URL and CSV column names were taken from Epoch's documentation but could not be exercised against the
  live site from the build sandbox; the parser is tested on fixtures of the documented layout. If a refresh reports an
  error, open an issue with the message shown on the Evidence page.
