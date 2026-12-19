# Deployment and operations

## Docker
Copy `.env.example` to `.env`, set a long random `AETHER_API_KEY`, and configure provider secrets. Run `docker compose up --build -d`. The dashboard is served on port 8000. The compose stack includes Ollama for local inference; pull models separately with `docker compose exec ollama ollama pull qwen2.5:7b`.

## Hosted models
Set `AETHER_OPENAI_BASE_URL` to an OpenAI-compatible API base (for OpenRouter, use its /api/v1 base), and `AETHER_OPENAI_API_KEY`. Provider model discovery and provider-reported pricing are metadata, not quality benchmarks. Register or feed independent benchmark evidence before a model can be selected.

## Benchmark feeds
Set `AETHER_BENCHMARK_FEED_URLS` to comma-separated HTTPS JSON feed URLs following [benchmark-feed-schema.json](benchmark-feed-schema.json). Feed records must carry source, benchmark, observation date and task category. Treat feed publishers as trusted administrators: this feed interface is not a public ingestion endpoint.

## Security and limits
The optional API key protects /v1 routes using the `x-api-key` header. Keep the service behind a reverse proxy with TLS, authentication, rate limits, request limits and network controls. The dashboard does not embed secrets. Do not expose an unauthenticated instance to the internet. Review SECURITY.md before deployment.
