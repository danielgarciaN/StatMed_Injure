from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import history_filters, service
from app.schemas.domain import Wellness
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["wellness"])


@router.get("/players/{player_id}/wellness", response_model=list[Wellness])
def history(
    player_id: UUID,
    filters: dict = Depends(history_filters),
    svc: MonitoringService = Depends(service),
):
    return svc.history(str(player_id), "wellness", **filters)
