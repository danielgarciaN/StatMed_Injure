"""API de StatMed Injury (FastAPI).

Capas: router (api/routes.py) -> servicio (services/monitoring.py) -> repositorio
(repositories/) -> base de datos (Supabase/Postgres) o ficheros locales del pipeline.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

from app.api.routes import router
from app.core.config import ROOT, Settings
from app.repositories.base import Repository
from app.repositories.postgres import PostgresRepository
from app.services.monitoring import MonitoringService, NotFound


def _pool(settings: Settings) -> ConnectionPool:
    assert settings.database_url is not None
    return ConnectionPool(
        settings.database_url.get_secret_value(),
        min_size=0,
        max_size=4,
        timeout=8,
        open=True,
        kwargs={
            "row_factory": dict_row,
            "connect_timeout": 8,
            # El pooler de Supabase en modo transacción no admite sentencias preparadas.
            "prepare_threshold": None,
        },
    )


def create_app(settings: Settings | None = None, repository: Repository | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None
        repo = repository
        if repo is None and settings.data_source == "postgres":
            assert settings.database_url is not None
            pool = _pool(settings)
            repo = PostgresRepository(pool)
        elif repo is None:
            from app.repositories.files import FilesRepository

            summary = settings.data_dir / "injury_summary.json"
            if not summary.exists():
                summary = ROOT / "models" / "results" / "injury_summary.json"
            # Ficheros procesados + (opcional) Supabase SOLO para la gestión de alertas, que
            # es lo único que se escribe y debe persistir entre peticiones en producción.
            actions = None
            if settings.database_url and settings.database_url.get_secret_value():
                pool = _pool(settings)
                actions = PostgresRepository(pool)
            repo = FilesRepository(settings.data_dir, summary, actions=actions)
        app.state.service = MonitoringService(repo)
        try:
            yield
        finally:
            if pool:
                pool.close()

    app = FastAPI(
        title="StatMed Injury API",
        version="1.0.0",
        description="Monitorización preventiva y apoyo a la decisión (datos SoccerMon).",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(router, prefix="/api/v1")

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": "Equipo o jugadora no encontrados"})

    async def unavailable(request: Request, exc: Exception):
        # Nunca se devuelven cadenas de conexión ni errores internos de la base de datos.
        return JSONResponse(status_code=503, content={"detail": "Fuente de datos no disponible"})

    app.add_exception_handler(DatabaseError, unavailable)
    app.add_exception_handler(PoolTimeout, unavailable)

    @app.get("/health", tags=["sistema"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/health", tags=["sistema"])
    def api_health() -> dict[str, str]:
        return {"status": "ok", "data_source": settings.data_source}

    return app


app = create_app()
