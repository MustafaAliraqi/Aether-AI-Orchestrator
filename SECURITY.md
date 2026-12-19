# Security policy

Aether is an early-stage self-hostable service. The current HTTP API has no built-in authentication or tenant isolation. Do not expose it directly to the public internet.

Before production deployment:
- Put the API behind an authenticated reverse proxy or implement application authentication.
- Restrict network access to the service and provider endpoints.
- Keep API keys in environment-based secret management, never in source control or browser code.
- Apply request size limits, rate limits, per-user budgets, and concurrency limits.
- Treat prompts, retrieved documents, provider metadata, and model outputs as untrusted.
- Use local-only routing for sensitive data and audit every hosted disclosure.
- Back up the SQLite catalog and protect its filesystem permissions.

Report vulnerabilities privately to the repository owner rather than publishing exploit details.
