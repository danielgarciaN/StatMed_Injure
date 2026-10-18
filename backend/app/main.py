from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg import OperationalError
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

from app.api.router import router
from app.core.config import ROOT, Settings
from app.repositories.mock import MockRepository
from app.repositories.postgres import PostgresRepository
from app.services.monitoring import PlayerNotFound


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None
        if settings.data_source == "postgres":
            assert settings.database_url is not None
            pool = ConnectionPool(
                settings.database_url.get_secret_value(),
                min_size=0,
                max_size=settings.db_pool_max_size,
                timeout=settings.db_pool_timeout,
                open=True,
                kwargs={
                    "row_factory": dict_row,
                    "connect_timeout": 5,
                    "prepare_threshold": None,
                    "options": "-c timezone=UTC -c statement_timeout=10000",
                },
            )
            app.state.repository = PostgresRepository(pool)
        else:
            app.state.repository = MockRepository(ROOT / "data/samples/synthetic.json")
        try:
            yield
        finally:
            if pool:
                pool.close()

    app = FastAPI(title="StatMed API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(router, prefix="/api/v1")

    @app.exception_handler(PlayerNotFound)
    async def player_not_found(request: Request, exc: PlayerNotFound):
        return JSONResponse(status_code=404, content={"detail": "Player not found"})

    async def unavailable(request: Request, exc: Exception):
        return JSONResponse(status_code=503, content={"detail": "Data source unavailable"})

    app.add_exception_handler(OperationalError, unavailable)
    app.add_exception_handler(PoolTimeout, unavailable)

    @app.get("/", tags=["system"])
    def root() -> dict[str, str]:
        return {"name": "StatMed API", "docs": "/docs", "version": "0.1.0"}

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
