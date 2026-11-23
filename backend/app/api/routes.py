"""Rutas de la API: solo reciben parámetros y delegan en el servicio."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from app import schemas
from app.core.security import require_access
from app.services.monitoring import MonitoringService

router = APIRouter(dependencies=[Depends(require_access)])


def service(request: Request) -> MonitoringService:
    return request.app.state.service


DateParam = Query(
    None, description="Fecha de consulta (ISO). Por defecto, el último día con datos."
)


@router.get("/teams", response_model=list[schemas.Team], tags=["equipos"])
def teams(svc: MonitoringService = Depends(service)):
    return svc.teams()


@router.get("/teams/{team_id}/dashboard", response_model=schemas.Dashboard, tags=["equipos"])
def dashboard(
    team_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)
):
    """¿Cómo está mi plantilla?"""
    return svc.dashboard(team_id, date)


@router.get("/teams/{team_id}/squad", response_model=schemas.Squad, tags=["equipos"])
def squad(team_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)):
    """¿Qué jugadora necesita revisión?"""
    return svc.squad(team_id, date)


@router.get("/teams/{team_id}/alerts", response_model=schemas.AlertList, tags=["alertas"])
def alerts(
    team_id: str,
    date: date | None = DateParam,
    days: int = Query(14, ge=1, le=90, description="Días hacia atrás desde la fecha"),
    level: Literal["attention", "priority"] | None = None,
    svc: MonitoringService = Depends(service),
):
    """¿Qué cambios relevantes se han detectado y por qué?"""
    return svc.alerts(team_id, date, days, level)


@router.get("/players/{player_id}", response_model=schemas.PlayerProfile, tags=["jugadoras"])
def player(
    player_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)
):
    """¿Qué le pasa a esta jugadora?"""
    return svc.profile(player_id, date)


@router.get("/players/{player_id}/series", response_model=schemas.PlayerSeries, tags=["jugadoras"])
def series(
    player_id: str,
    date: date | None = DateParam,
    days: int = Query(120, ge=14, le=731),
    svc: MonitoringService = Depends(service),
):
    """Evolución diaria de carga y bienestar con su rango habitual."""
    return svc.series(player_id, date, days)


@router.get("/players/{player_id}/timeline", response_model=schemas.Timeline, tags=["jugadoras"])
def timeline(
    player_id: str,
    date: date | None = DateParam,
    days: int = Query(60, ge=7, le=365),
    svc: MonitoringService = Depends(service),
):
    return svc.timeline(player_id, date, days)


@router.get(
    "/players/{player_id}/injuries", response_model=schemas.InjuryHistory, tags=["jugadoras"]
)
def injuries(
    player_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)
):
    return svc.injuries(player_id, date)


@router.get("/model-insights", response_model=schemas.ModelInsights, tags=["modelo"])
def model_insights(svc: MonitoringService = Depends(service)):
    return svc.model_insights()


@router.get("/meta", response_model=schemas.Meta, tags=["metadatos"])
def meta(svc: MonitoringService = Depends(service)):
    return svc.meta()
