from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"
    log_json: bool = False

    database_url: str = "postgresql+asyncpg://tablesaas:tablesaas@localhost:5432/tablesaas"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = Field(default="change-me", min_length=8)
    jwt_algorithm: str = "HS256"
    jwt_access_ttl_minutes: int = 60

    storage_backend: Literal["local", "s3"] = "local"
    storage_local_path: str = "./data/storage"
    s3_endpoint_url: str | None = None
    s3_region: str = "us-east-1"
    s3_bucket: str = "tablesaas"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None

    max_upload_bytes: int = 25 * 1024 * 1024
    free_plan_monthly_quota: int = 10
    pro_plan_monthly_quota: int = 1000

    cors_origins: str = "*"

    rate_limit_enabled: bool = True
    rate_limit_anon_per_minute: int = 30
    rate_limit_user_per_minute: int = 120
    rate_limit_auth_per_minute: int = 10

    input_retention_days: int = 30
    output_retention_days: int = 90

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
