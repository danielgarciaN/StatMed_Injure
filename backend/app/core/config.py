"""Configuración del backend (variables de entorno; nunca valores en el código)."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
# Instantánea de los datos YA procesados por el pipeline, incluida en el despliegue
# (scripts/build_deploy_snapshot.py). En local, si no existe, se lee data/.
SNAPSHOT_DIR = BACKEND_DIR / "snapshot"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    # postgres = Supabase (producción). files = lee la salida local del pipeline
    # (data/), útil para ejecutar el proyecto sin credenciales.
    data_source: Literal["postgres", "files"] = "postgres"
    database_url: SecretStr | None = None
    data_dir: Path = SNAPSHOT_DIR if (SNAPSHOT_DIR / "gold").exists() else ROOT / "data"
    api_access_token: SecretStr | None = None
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def validate_access(self) -> "Settings":
        if self.data_source == "postgres":
            if not self.database_url or not self.database_url.get_secret_value():
                raise ValueError("DATABASE_URL es obligatoria con DATA_SOURCE=postgres")
        token = self.api_access_token.get_secret_value() if self.api_access_token else ""
        if self.app_env == "production" and len(token) < 32:
            raise ValueError("API_ACCESS_TOKEN (>= 32 caracteres) es obligatorio en producción")
        return self
