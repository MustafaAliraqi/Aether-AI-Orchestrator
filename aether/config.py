from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AETHER_", env_file=".env", extra="ignore")
    env: str = "development"
    catalog_db_path: str = ".aether/models.sqlite3"
    host: str = "0.0.0.0"
    port: int = 8000
    default_budget_usd: float = 0.25
    max_parallel_tasks: int = 4
    quality_regret_tolerance: float = 0.04
    ollama_url: str = "http://localhost:11434"
    openai_base_url: str = ""
    openai_api_key: str = ""
    openai_models: str = ""
    http_timeout: float = 90.0
    verify_outputs: bool = False
    api_key: str = ""
    max_prompt_chars: int = 100000
    retry_attempts: int = 2
    benchmark_feed_urls: str = ""
    @property
    def configured_openai_models(self) -> list[str]:
        return [x.strip() for x in self.openai_models.split(",") if x.strip()]
    @property
    def configured_benchmark_feeds(self) -> list[str]:
        return [x.strip() for x in self.benchmark_feed_urls.split(",") if x.strip()]

settings = Settings()
