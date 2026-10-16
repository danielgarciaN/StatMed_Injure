from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import history_filters, service
from app.schemas.domain import Alert, AlertStatus
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=list[Alert])
def alerts(
    status: AlertStatus | None = None,
    filters: dict = Depends(history_filters),
    svc: MonitoringService = Depends(service),
):
    return svc.list_rows("alerts", status=status, **filters)


@router.get("/players/{player_id}/alerts", response_model=list[Alert])
def player_alerts(
    player_id: UUID,
    status: AlertStatus | None = None,
    filters: dict = Depends(history_filters),
    svc: MonitoringService = Depends(service),
):
    return svc.history(str(player_id), "alerts", status=status, **filters)
