from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.dependencies import pagination, service
from app.schemas.domain import Player
from app.services.monitoring import MonitoringService

router = APIRouter(tags=["players"])


@router.get("/players", response_model=list[Player])
def list_players(filters: dict = Depends(pagination), svc: MonitoringService = Depends(service)):
    return svc.list_rows("players", **filters)


@router.get("/players/{player_id}", response_model=Player)
def get_player(player_id: UUID, svc: MonitoringService = Depends(service)):
    return svc.player(str(player_id))
