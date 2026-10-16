from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends

from app.api.dependencies import service
from app.schemas.domain import TeamOverview
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["team"])


@router.get("/team/overview", response_model=TeamOverview)
def overview(as_of: date | None = None, svc: MonitoringService = Depends(service)):
    return svc.overview(as_of or datetime.now(UTC).date())
