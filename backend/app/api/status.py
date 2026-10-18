from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from psycopg import Error as DatabaseError
from psycopg_pool import PoolTimeout
from pydantic import BaseModel

from app.repositories.base import Repository

router = APIRouter(tags=["system"])


class Readiness(BaseModel):
    status: Literal["ok"] = "ok"
    data_source: Literal["mock", "postgres"]


@router.get("/status", response_model=Readiness)
def status(request: Request) -> Readiness:
    """Check access to application data, even when the dataset is still empty."""
    repository: Repository = request.app.state.repository
    try:
        repository.rows("players", limit=1)
    except (DatabaseError, PoolTimeout):
        # Connection strings and database errors must not reach API callers.
        raise HTTPException(503, "Data source unavailable") from None
    return Readiness(data_source=request.app.state.settings.data_source)
