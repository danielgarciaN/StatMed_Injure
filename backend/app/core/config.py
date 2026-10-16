from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    app_env: Literal["development", "test", "production"] = "development"
    data_source: Literal["mock", "postgres"] = "mock"
    database_url: SecretStr | None = None
    api_access_token: SecretStr | None = None
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def validate_access(self) -> "Settings":
        if self.data_source == "postgres":
            if not self.database_url or not self.database_url.get_secret_value():
                raise ValueError("DATABASE_URL is required in postgres mode")
            if not self.api_access_token or len(self.api_access_token.get_secret_value()) < 32:
                raise ValueError("API_ACCESS_TOKEN must contain at least 32 characters")
        if self.app_env == "production" and self.data_source == "mock":
            raise ValueError("Mock data is development-only")
        return self
