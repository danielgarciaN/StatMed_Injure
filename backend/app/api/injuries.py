from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import history_filters, service
from app.schemas.domain import Injury
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["injuries"])


@router.get("/players/{player_id}/injuries", response_model=list[Injury])
def history(
    player_id: UUID,
    filters: dict = Depends(history_filters),
    svc: MonitoringService = Depends(service),
):
    return svc.history(str(player_id), "injuries", **filters)
