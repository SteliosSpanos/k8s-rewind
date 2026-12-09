from pydantic_settings import BaseSettings, SettingsConfigDict


class ScraperSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCRAPER_", env_file=".env", extra="ignore"
    )

    user_agent: str
    interval_seconds: int = 300
    timeout_seconds: float = 20.0
    max_bytes: int = 5_000_000
    http_port: int = 8000
