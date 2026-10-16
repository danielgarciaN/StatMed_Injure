from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import history_filters, service
from app.schemas.domain import SessionMetric
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["metrics"])


@router.get("/players/{player_id}/metrics", response_model=list[SessionMetric])
def history(
    player_id: UUID,
    filters: dict = Depends(history_filters),
    svc: MonitoringService = Depends(service),
):
    return svc.history(str(player_id), "player_session_metrics", **filters)
