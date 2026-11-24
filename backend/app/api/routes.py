"""Rutas de la API: solo reciben parámetros y delegan en el servicio."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request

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
    """¿Qué jugador necesita revisión?"""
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


@router.get("/alerts/{alert_id}", response_model=schemas.Alert, tags=["alertas"])
def alert(alert_id: str, svc: MonitoringService = Depends(service)):
    """Detalle de una alerta: sus señales con valor actual, habitual, cambio y desde cuándo."""
    return svc.alert(alert_id)


@router.post("/alerts/{alert_id}/actions", response_model=schemas.Alert, tags=["alertas"])
def add_alert_action(
    alert_id: str, payload: schemas.AlertActionIn, svc: MonitoringService = Depends(service)
):
    """Registra una actuación MANUAL del staff (estado, actuación, observación, autor).
    Solo inserta: el historial no se edita ni se borra."""
    if not payload.author.strip():
        raise HTTPException(status_code=422, detail="El autor es obligatorio")
    return svc.add_alert_action(alert_id, payload)


@router.get("/players/{player_id}", response_model=schemas.PlayerProfile, tags=["jugadores"])
def player(
    player_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)
):
    """¿Qué le pasa a este jugador?"""
    return svc.profile(player_id, date)


@router.get("/players/{player_id}/series", response_model=schemas.PlayerSeries, tags=["jugadores"])
def series(
    player_id: str,
    date: date | None = DateParam,
    days: int = Query(120, ge=7, le=731),
    period: Literal["7d", "28d", "3m", "season"] | None = Query(
        None, description="Periodo: 7d, 28d, 3m o temporada (tiene prioridad sobre days)"
    ),
    svc: MonitoringService = Depends(service),
):
    """Evolución diaria de carga y bienestar con su rango habitual."""
    return svc.series(player_id, date, days, period)


@router.get(
    "/players/{player_id}/prediction", response_model=schemas.PlayerPrediction, tags=["modelo"]
)
def prediction(
    player_id: str,
    date: date | None = DateParam,
    type: Literal["injury", "recovery", "readiness"] = "injury",
    svc: MonitoringService = Depends(service),
):
    """Salida de un modelo de ML (lesión o recuperación), separada de la monitorización."""
    return svc.prediction(player_id, date, type)


@router.get(
    "/players/{player_id}/prediction-history",
    response_model=schemas.PredictionHistory,
    tags=["modelo"],
)
def prediction_history(
    player_id: str,
    date: date | None = DateParam,
    days: int = Query(120, ge=7, le=731),
    type: Literal["injury", "recovery", "readiness"] = "injury",
    svc: MonitoringService = Depends(service),
):
    """Histórico de predicciones reales (solo modelo aprobado) con los eventos reales."""
    return svc.prediction_history(player_id, date, days, type)


@router.get(
    "/players/{player_id}/injuries/{episode_id}/backtest",
    response_model=schemas.Backtest,
    tags=["jugadores"],
)
def backtest(player_id: str, episode_id: str, svc: MonitoringService = Depends(service)):
    """¿Qué veía el sistema en los 7 días previos a una molestia pasada?"""
    return svc.backtest(player_id, episode_id)


@router.get("/players/{player_id}/timeline", response_model=schemas.Timeline, tags=["jugadores"])
def timeline(
    player_id: str,
    date: date | None = DateParam,
    days: int = Query(60, ge=7, le=365),
    svc: MonitoringService = Depends(service),
):
    return svc.timeline(player_id, date, days)


@router.get(
    "/players/{player_id}/injuries", response_model=schemas.InjuryHistory, tags=["jugadores"]
)
def injuries(
    player_id: str, date: date | None = DateParam, svc: MonitoringService = Depends(service)
):
    return svc.injuries(player_id, date)


@router.get(
    "/teams/{team_id}/predictions",
    response_model=schemas.PredictionRanking,
    tags=["modelo"],
)
def prediction_ranking(
    team_id: str,
    date: date | None = DateParam,
    model: Literal["recovery", "readiness", "injury"] = "recovery",
    svc: MonitoringService = Depends(service),
):
    """¿Qué jugadores merecen atención según los modelos? Solo modelos aprobados."""
    return svc.prediction_ranking(team_id, date, model)


@router.get("/predictions", response_model=schemas.PredictionsOverview, tags=["modelo"])
def predictions(svc: MonitoringService = Depends(service)):
    """Qué modelos existen, qué predicen, con qué datos, qué precisión y en qué estado."""
    return svc.predictions_overview()


@router.get("/model-insights", response_model=schemas.ModelInsights, tags=["modelo"])
def model_insights(svc: MonitoringService = Depends(service)):
    return svc.model_insights()


@router.get("/meta", response_model=schemas.Meta, tags=["metadatos"])
def meta(svc: MonitoringService = Depends(service)):
    return svc.meta()
