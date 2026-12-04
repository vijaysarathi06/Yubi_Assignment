from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VoiceGuard"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    AUDITOR_VERSION: str = "1.0.0"

    # Default to local SQLite when DATABASE_URL is not overridden by Docker/Prod
    DATABASE_URL: str = "sqlite+aiosqlite:///./voiceguard.db"

    # AI Provider
    AI_PROVIDER: str = "mock"  # "mock" | "openai"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 5.0
    AI_MAX_RETRIES: int = 2
    AI_RATE_LIMIT_RPS: int = 20

    # Ingestion & Security Limits
    MAX_REQUEST_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_BATCH_SIZE: int = 500
    MAX_TRANSCRIPT_TURNS: int = 2000
    MAX_TURN_CHARS: int = 10000
    RATE_LIMIT_PER_MINUTE: int = 600
    AUTO_SEED_ON_STARTUP: bool = True

    # Alerting Thresholds
    ALERT_CRITICAL_RISK_THRESHOLD: int = 80
    ALERT_HIGH_RISK_AGENT_COUNT: int = 3
    ALERT_SPIKE_WINDOW_MINUTES: int = 60
    ALERT_SPIKE_VIOLATION_RATE: float = 0.35

    # CORS
    CORS_ORIGINS: str = "*"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
