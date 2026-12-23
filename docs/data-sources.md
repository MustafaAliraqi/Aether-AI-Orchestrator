# Where the model intelligence comes from

Aether never invents scores. Every number in a plan traces back to a source, a metric and a date
(see the *Evidence* entries on each model: `GET /v1/models`).

**Benchmark evidence requires no paid API and no API key at all.** Artificial Analysis has been replaced by the
public [Local LLM Leaderboard](https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard) (by OpenEvals), which
publishes downloadable JSON tables of open-weight quants and fine-tunes evaluated with [Harbor](https://github.com/NielsRogge/harbor-hf-jobs)
on Hugging Face Jobs.

| Source | What Aether reads | Access | Status |
|---|---|---|---|
| **Local LLM Leaderboard** (`llb:*`) | `DeepSWE` pass rate (113 tasks), `Terminal-Bench 2.1` (88 scored tasks), `Terminal-Bench 4.1` 50-task subset, and `PLE` (29 quantitative engineering tasks), plus HF `repo` and quant/engine metadata | Public JSON files on Hugging Face; **no key**, no per-day quota | Implemented (primary benchmark source) |
| **Epoch AI** | Epoch Capabilities Index and model accessibility (open weights vs API) from `benchmark_data.zip` | No key, CC BY 4.0 | Implemented (ECI + open-weight flags) |
| OpenRouter / any OpenAI-compatible endpoint | Live model list, per-token prices, free (`$0`) models | Your endpoint | Implemented (the price that wins) |
| Ollama | Locally installed models | Local | Implemented |
| Trusted JSON feeds | Anything you normalise yourself (`docs/benchmark-feed-schema.json`) | URL | Implemented |
| Vectara HHEM, LMArena, own local evals | Hallucination / preference / your workload | — | Via trusted JSON feeds or `import-profiles` |

## Metric keys and task mapping
Raw published percentages (0–100) are stored in evidence `score_raw`; min–max normalised values (0–1, within each source)
are used for quality:

- `llb:deepswe` → DeepSWE pass rate (software engineering agent tasks)
- `llb:tb21` → Terminal-Bench 2.1 score (terminal agent tasks)
- `llb:tb41` → Terminal-Bench 4.1 subset score (when published, i.e. minimum coverage met)
- `llb:ple` → PLE score (quantitative physical/engineering exam)

In `aether/taxonomy.py`:
- **coding** uses `llb:deepswe`, `llb:tb21`, `llb:tb41` as **direct** evidence.
- **reasoning** uses `llb:ple` as direct evidence; otherwise agentic scores as flagged *proxy*.
- **general** uses `llb:deepswe`, `llb:tb21` and `epoch:eci` (direct for general tasks).
- **math / research / writing / extraction / classification** fall back to flagged *proxy* evidence (or stay unrated
  when `AETHER_ALLOW_PROXY_EVIDENCE=false`).

## Rules and caveats
- **Null stays unknown**: rows whose score is `null` (still running or below minimum task coverage) contribute no metric.
  A failed refresh keeps the previously cached scores in use and shows the error on the Evidence page.
- **Specific quants, conservative matching**: leaderboard rows are specific quants and serving stacks (GGUF on llama.cpp,
  FP8/NVFP4 on vLLM, EXL3 on TabbyAPI, MLX on oMLX, or API reference runs). Exact Hugging Face `repo` ids match by full string
  (`exact_aliases`); plain base variants also match by `base_model` tokens. Fine-tunes (ThinkingCap, QUASAR, Uncensored, …)
  do **not** attach the bare base-model alias, so a base model never inherits a fine-tune's scores. When several variants
  still match one model (e.g. multiple quant levels), Aether uses the **lowest** score and marks the match `ambiguous`.
- **No price or speed hallucination**: `cost_per_task` in `results.json` is GPU rental / benchmark-run cost per agent task,
  *not* a token price, and agent wall time is not tok/s. Aether never converts them into token prices or throughput.
  Prices come from your provider; open-weight flags come from local engines / Epoch AI (API rows leave the flag unknown here).
- **Refreshes** are cached for `AETHER_SOURCE_TTL_HOURS` (default 24). Set `AETHER_LEADERBOARD_BASE_URL` to a mirror or local
  directory server serving the same five JSON files (`index.json`, `results.json`, `tb21.json`, `tb41.json`, `ple.json`),
  or disable with `AETHER_LEADERBOARD_ENABLED=false`.
- **Running your own benchmarks**: the leaderboard's runner is open source (`NielsRogge/harbor-hf-jobs`). You can evaluate
  a specific quant on your own hardware with DeepSWE / Terminal-Bench and import the results through
  `aether import-profiles` or `AETHER_BENCHMARK_FEED_URLS` for an exact local match.

## Licensing and attribution
- Credit **Local LLM Leaderboard by OpenEvals** (link shown in the GUI footer and `GET /v1/sources`). The Space card does
  not declare a license; its JSON files are publicly downloadable. Benchmark datasets (DeepSWE, Terminal-Bench, PLE)
  and evaluated model weights keep their own licenses — check a model repo's license before commercial redistribution.
- Epoch AI data is CC BY 4.0: credit Epoch AI.
- Artificial Analysis data is no longer fetched. On first run after upgrading, Aether automatically purges legacy
  `artificial_analysis` evidence, `aa:*` metrics and cached AA metadata from the local SQLite catalog.
