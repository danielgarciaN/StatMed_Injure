"""Contrato de la API (lo que consume el frontend). Estable y tipado.

Separación de conceptos, visible en los nombres:
    datos (Gold) -> métricas derivadas -> señales (Signal) -> alertas (Alert) -> modelo
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

AttentionLevel = Literal["priority", "attention", "normal", "no_data"]
Condition = Literal["complaint_major", "complaint_minor", "illness", "no_issues"]
ReadingStatus = Literal["within", "below", "above", "no_reference", "no_data"]
Trend = Literal["up", "down", "stable"]
AlertCategory = Literal["load", "wellness", "complaint", "illness"]
AlertStatus = Literal["pending", "reviewed", "dismissed"]


class Team(BaseModel):
    team_id: str
    name: str
    organization: str | None = None
    players: int
    first_date: date
    last_date: date
    default_date: date


class MetricReading(BaseModel):
    """Patrón de métrica: valor actual + referencia habitual + cambio + tendencia."""

    metric: str
    label: str
    scale: str
    higher_is_better: bool
    value: float | None
    value_date: date | None
    usual: float | None
    usual_low: float | None
    usual_high: float | None
    delta: float | None
    recent_mean: float | None
    trend: Trend | None
    status: ReadingStatus


class Signal(BaseModel):
    signal_type: Literal[
        "wellness_below_usual",
        "load_above_usual",
        "complaint_reported",
        "illness_reported",
        "recent_complaint",
        "readiness_low",
    ]
    metric: str
    label: str
    level: Literal["attention", "priority"]
    value: float | None
    usual: float | None
    usual_low: float | None
    usual_high: float | None
    delta: float | None
    streak: int
    since_date: date
    explanation: str
    category: AlertCategory
    category_label: str
    direction: Literal["up", "down"] | None


class Questionnaire(BaseModel):
    """Registro de cuestionarios: completados / esperados en los últimos 7 días."""

    completed: int
    expected: int


class Alert(BaseModel):
    """Salida del motor de alertas: 1 alerta por jugador y día que agrupa N señales."""

    alert_id: str
    player_id: str
    player_code: str
    player_name: str
    photo_url: str | None
    position_label: str | None
    date: date
    level: Literal["attention", "priority"]
    categories: list[AlertCategory]
    category_labels: list[str]
    status: AlertStatus
    status_label: str
    title: str
    context: str
    n_signals: int
    signals: list[Signal]
    rules_version: str


class PlayerSummary(BaseModel):
    """Fila de la plantilla: estado de una jugadora en la fecha consultada."""

    player_id: str
    player_code: str
    player_name: str
    photo_url: str | None
    position: str | None
    position_label: str | None
    attention_level: AttentionLevel
    condition: Condition
    condition_label: str
    complaint_areas: list[str]
    complaint_since: date | None
    load: MetricReading
    fatigue: MetricReading
    readiness: MetricReading
    soreness: MetricReading
    sleep_quality: MetricReading
    wellness_score: float | None
    wellness_score_usual: float | None
    active_alerts: int
    alert_title: str | None
    alert_categories: list[str]
    last_report_date: date | None
    questionnaire: Questionnaire | None


class DashboardCounts(BaseModel):
    squad: int
    normal: int
    attention: int
    priority: int
    no_data: int
    with_complaint: int
    reported_today: int


class TeamMetric(BaseModel):
    """Métrica de equipo: media de hoy frente a la media de los 7 días anteriores."""

    metric: str
    label: str
    scale: str
    team_mean: float | None
    team_mean_7d: float | None
    delta: float | None
    n_reported: int


class ModelSnapshot(BaseModel):
    """Resumen del MODELO para el equipo en la fecha (solo si hay modelo aprobado)."""

    available: bool
    model_type: Literal["injury", "recovery"] = "injury"
    title: str | None = None
    horizon_days: int | None = None
    model_version: str | None = None
    players_scored: int = 0
    insufficient_data: int = 0
    elevated: int = 0
    moderate: int = 0
    low: int = 0


class TeamTrendPoint(BaseModel):
    date: date
    load_mean: float | None
    readiness_mean: float | None
    fatigue_mean: float | None
    reported_share: float
    alerts: int
    match_day: bool


class Window(BaseModel):
    """Ventanas de las reglas (para que la UI no escriba números fijos)."""

    alert_active_days: int
    no_data_days: int
    reference_window_days: int


class Dashboard(BaseModel):
    team: Team
    date: date
    window: Window
    counts: DashboardCounts
    wellness_index: TeamMetric
    model: ModelSnapshot
    recovery: ModelSnapshot
    attention_players: list[PlayerSummary]
    recent_alerts: list[Alert]
    wellness: list[TeamMetric]
    trend: list[TeamTrendPoint]


class Squad(BaseModel):
    team: Team
    date: date
    players: list[PlayerSummary]


class AlertList(BaseModel):
    team: Team
    date: date
    days: int
    alerts: list[Alert]


class GpsSummary(BaseModel):
    """Carga externa (GPS) de los últimos días. None si no hay cobertura GPS."""

    distance_7d_sum: float | None
    hsr_7d_sum: float | None
    sprint_7d_sum: float | None
    accdec_7d_sum: float | None
    max_speed_28d: float | None
    gps_days_7d: float | None
    last_date: date | None
    last_distance_m: float | None
    last_max_speed_kmh: float | None


class LoadSummary(BaseModel):
    daily_load: float | None
    load_7d: MetricReading
    load_28d_sum: float | None
    acwr: float | None
    monotony_7d: float | None
    sessions_7d: float | None
    minutes_7d: float | None
    rpe_mean_7d: float | None
    days_since_last_session: float | None
    gps: GpsSummary | None = None


class PlayerInfo(BaseModel):
    """Ficha del jugador. Los atributos opcionales son None si la fuente no los tiene."""

    player_id: str
    player_code: str
    player_name: str
    team_id: str
    team_name: str
    first_date: date
    last_date: date
    observed_days: int
    past_episodes: int
    photo_url: str | None
    shirt_number: int | None
    position: str | None
    position_label: str | None
    age: int | None
    height_cm: float | None
    weight_kg: float | None
    dominant_foot_label: str | None
    last_session_date: date | None
    last_update_date: date | None


class MetricRef(BaseModel):
    metric: str
    label: str


class MonitoringProfile(BaseModel):
    """Perfil de seguimiento: qué se destaca y con qué referencia (configurable por jugador)."""

    source: Literal["default", "staff"]
    priority_metrics: list[MetricRef]
    reference_window_days: int
    custom_limits: dict
    tests: list[str]
    rtp_phase: str | None


class PlayerProfile(BaseModel):
    player: PlayerInfo
    date: date
    in_observed_period: bool
    attention_level: AttentionLevel
    condition: Condition
    condition_label: str
    complaint_areas: list[str]
    complaint_since: date | None
    active_alert: Alert | None
    wellness: list[MetricReading]
    load: LoadSummary
    questionnaire: Questionnaire | None
    monitoring_profile: MonitoringProfile


class RangePoint(BaseModel):
    value: float | None
    usual: float | None
    low: float | None
    high: float | None


class SeriesPoint(BaseModel):
    date: date
    daily_load: float
    session_minutes: float
    n_sessions: int
    rpe_mean: float | None
    load_7d: RangePoint
    atl_7d: float | None
    ctl_28d: float | None
    ctl_42d: float | None
    acwr: float | None
    monotony_7d: float | None
    wellness: dict[str, RangePoint]
    in_injury_episode: bool
    injury_reported: bool
    illness_reported: bool
    team_match_day: bool
    alert_level: Literal["attention", "priority"] | None
    total_distance_m: float | None = None
    hsr_distance_m: float | None = None
    max_speed_kmh: float | None = None


class ReferenceBand(BaseModel):
    """Zonas de referencia del equipo (contexto, no umbral de riesgo)."""

    p75: float
    p90: float


class PlayerSeries(BaseModel):
    player_id: str
    date_from: date
    date_to: date
    points: list[SeriesPoint]
    load_7d_team_reference: ReferenceBand | None = None


class TimelineEvent(BaseModel):
    date: date
    kind: Literal["session", "match", "alert", "complaint", "illness", "episode_start"]
    title: str
    detail: str
    tone: Literal["neutral", "attention", "priority"]


class Timeline(BaseModel):
    player_id: str
    date_from: date
    date_to: date
    events: list[TimelineEvent]


class InjuryEpisode(BaseModel):
    episode_id: str
    start_date: date
    end_date: date
    duration_days: int
    n_report_days: int
    body_areas: list[str]
    max_severity: Literal["minor", "major"]
    severity_label: str
    onset_observed: bool
    open_at_date: bool


class InjuryHistory(BaseModel):
    player_id: str
    date: date
    episodes: list[InjuryEpisode]
    note: str


class PredictionFactor(BaseModel):
    """Contribución real del modelo a ESTA predicción (SHAP / coeficiente × valor)."""

    label: str
    contribution: float
    direction: Literal["up", "down"]


ModelType = Literal["injury", "recovery"]
ModelStatus = Literal["approved", "experimental", "rejected", "none"]


class PlayerPrediction(BaseModel):
    """Salida de un modelo (lesión o recuperación) para un jugador. Separada de la
    monitorización estadística y entre tipos."""

    model_type: ModelType
    status: ModelStatus
    available: bool
    status_label: str
    title: str
    reason: str | None
    what_it_does: str
    model_name: str | None = None
    model_version: str | None = None
    target: str | None = None
    horizon_days: int | None = None
    output_date: date | None = None
    level: Literal["low", "moderate", "elevated", "insufficient_data"] | None = None
    level_label: str | None = None
    percentile: int | None = None
    data_coverage: Literal["high", "medium", "low"] | None = None
    data_coverage_label: str | None = None
    factors: list[PredictionFactor] = []
    disclaimer: str


class PredictionPoint(BaseModel):
    date: date
    score: float
    percentile: int | None
    level: str


class PredictionHistory(BaseModel):
    """Histórico de predicciones REALES (solo modelo aprobado) con los eventos reales."""

    model_type: ModelType
    status: ModelStatus
    available: bool
    points: list[PredictionPoint]
    events: list[date]
    event_label: str
    method_note: str | None = None


class BacktestDay(BaseModel):
    date: date
    daily_load: float | None
    readings: dict[str, float | None]
    signals: list[str]
    alert_level: Literal["attention", "priority"] | None
    model_score_percentile: int | None


class Backtest(BaseModel):
    """¿Qué veía el sistema antes de una molestia pasada? (7 días previos)."""

    player_id: str
    episode_id: str
    onset_date: date
    body_areas: list[str]
    severity_label: str
    days: list[BacktestDay]
    model_status: ModelStatus
    model_note: str


class ModelCandidate(BaseModel):
    name: str
    label: str
    kind: Literal["baseline", "model"]
    pr_auc_temporal: float
    pr_auc_temporal_ci: list[float]
    pr_auc_by_player: float
    pr_auc_by_player_ci: list[float]
    roc_auc_temporal: float
    recall_top_temporal: float
    precision_top_temporal: float
    selection_score: float


class ModelFactor(BaseModel):
    label: str
    direction: str


class ModelInsights(BaseModel):
    available: bool
    shown_in_product: bool
    headline: str
    conclusion: str
    target: str | None = None
    horizon_days: int | None = None
    rows: int | None = None
    positives: int | None = None
    prevalence: float | None = None
    players_with_positives: int | None = None
    best_baseline: str | None = None
    selected: str | None = None
    top_share: float | None = None
    candidates: list[ModelCandidate] = []
    factors: list[ModelFactor] = []
    horizons: list[dict] = []
    best_model: str | None = None
    registry_version: str | None = None
    cautions: list[str] = []
    created_at: str | None = None


class DictionaryEntry(BaseModel):
    table_name: str
    column_name: str
    type: str
    unit: str
    description: str
    nullable: str


class Meta(BaseModel):
    source: dict
    pipeline: dict
    rules: dict
    metrics: dict
    not_available: list[str]
    limitations: list[str]
    data_dictionary: list[DictionaryEntry]
