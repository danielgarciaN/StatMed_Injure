from datetime import date

from fastapi import HTTPException, Query, Request

from app.services.monitoring import MonitoringService


def service(request: Request) -> MonitoringService:
    return MonitoringService(request.app.state.repository)


def pagination(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)) -> dict:
    return {"limit": limit, "offset": offset}


def history_filters(
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must be <= date_to")
    return {"date_from": date_from, "date_to": date_to, "limit": limit, "offset": offset}
