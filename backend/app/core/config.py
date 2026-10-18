from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    data_source: Literal["mock", "postgres"] = "mock"
    database_url: SecretStr | None = None
    api_access_token: SecretStr | None = None
    vercel_env: str | None = None
    db_pool_max_size: int = Field(default=5, ge=1, le=20)
    db_pool_timeout: float = Field(default=5, gt=0, le=7)
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def validate_access(self) -> "Settings":
        if self.data_source == "postgres":
            if not self.database_url or not self.database_url.get_secret_value():
                raise ValueError("DATABASE_URL is required in postgres mode")
            if not self.api_access_token or len(self.api_access_token.get_secret_value()) < 32:
                raise ValueError("API_ACCESS_TOKEN must contain at least 32 characters")
        if (
            self.app_env == "production" or self.vercel_env in {"preview", "production"}
        ) and self.data_source == "mock":
            raise ValueError("Mock data is development-only")
        return self
