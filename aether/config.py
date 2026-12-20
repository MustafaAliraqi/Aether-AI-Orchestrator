from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_KEY = "replace-with-a-long-random-secret"
APP_ORIGINS = ("tauri://localhost,http://tauri.localhost,https://tauri.localhost,"
               "capacitor://localhost,ionic://localhost,http://localhost,https://localhost")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AETHER_", env_file=".env", extra="ignore")
    env: str = "development"
    catalog_db_path: str = ".aether/models.sqlite3"
    host: str = "0.0.0.0"
    port: int = 8000
    default_budget_usd: float = 0.25
    max_parallel_tasks: int = 4
    max_context_chars: int = 12000
    # Selection policy. Tolerance applies to "hard" tasks; medium x2, easy x4.
    quality_regret_tolerance: float = 0.04
    weight_cost: float = 0.45
    weight_reliability: float = 0.25
    weight_speed: float = 0.10
    weight_quality: float = 0.20
    default_access: str = "open_free"
    allow_proxy_evidence: bool = True
    # Planner agent
    use_llm_planner: bool = True
    planner_model: str = ""
    # Providers
    ollama_url: str = "http://localhost:11434"
    openai_base_url: str = ""
    openai_api_key: str = ""
    openai_models: str = ""
    http_timeout: float = 90.0
    verify_outputs: bool = False
    api_key: str = ""
    cors_origins: str = APP_ORIGINS
    max_prompt_chars: int = 100000
    retry_attempts: int = 2
    # Benchmark intelligence
    benchmark_feed_urls: str = ""
    aa_api_key: str = Field(default="", validation_alias=AliasChoices(
        "AETHER_AA_API_KEY", "ARTIFICIAL_ANALYSIS_API_KEY"))
    aa_endpoint: str = "auto"  # auto | pro | free
    epoch_enabled: bool = True
    epoch_url: str = "https://epoch.ai/data/benchmark_data.zip"
    source_ttl_hours: float = 24.0

    @property
    def configured_openai_models(self) -> list[str]:
        return [x.strip() for x in self.openai_models.split(",") if x.strip()]

    @property
    def configured_benchmark_feeds(self) -> list[str]:
        return [x.strip() for x in self.benchmark_feed_urls.split(",") if x.strip()]

    @property
    def cors_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @property
    def effective_api_key(self) -> str:
        return "" if self.api_key == PLACEHOLDER_KEY else self.api_key


settings = Settings()
