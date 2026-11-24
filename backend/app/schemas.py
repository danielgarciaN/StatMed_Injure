"""Contrato de la API (lo que consume el frontend). Estable y tipado.

Separación de conceptos, visible en los nombres:
    datos (Gold) -> métricas derivadas -> señales (Signal) -> alertas (Alert) -> modelo
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

AttentionLevel = Literal["priority", "attention", "normal", "no_data"]
Condition = Literal["complaint_major", "complaint_minor", "illness", "no_issues"]
ReadingStatus = Literal["within", "below", "above", "no_reference", "no_data"]
Trend = Literal["up", "down", "stable"]
AlertCategory = Literal["load", "wellness", "complaint", "illness"]
AlertStatus = Literal["pending", "in_follow_up", "resolved", "dismissed"]


class Team(BaseModel):
    team_id: str
    name: str
    organization: str | None = None
    players: int
    first_date: date
    last_date: date
    default_date: date
    # "real" = SoccerMon. "demo" = SoccerMon + escenarios sintéticos (MODO VALIDACIÓN).
    dataset_mode: Literal["real", "demo"] = "real"


HealthDirection = Literal["improving", "worsening", "stable", "higher", "lower"]
Tone = Literal["favorable", "unfavorable", "neutral", "muted"]


class MetricReading(BaseModel):
    """Patrón de métrica: valor actual + referencia habitual + cambio + tendencia.

    ``raw_change`` es el cambio numérico (valor − habitual). ``health_direction`` es el
    cambio de ESTADO (mejora / empeora / estable), decidido en la API con la definición
    central de la métrica. La UI pinta ``tone`` y escribe ``state_label``/``change_label``.
    """

    metric: str
    label: str
    scale: str
    description: str = ""
    higher_is_better: bool | None
    value: float | None
    value_date: date | None
    usual: float | None
    usual_low: float | None
    usual_high: float | None
    delta: float | None
    recent_mean: float | None
    trend: Trend | None
    status: ReadingStatus
    raw_change: float | None = None
    health_direction: HealthDirection | None = None
    state_label: str = ""
    change_label: str | None = None
    tone: Tone = "muted"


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
    state_label: str | None = None


class Questionnaire(BaseModel):
    """Registro de cuestionarios: completados / esperados en los últimos 7 días."""

    completed: int
    expected: int


class AlertActionIn(BaseModel):
    """Actuación MANUAL del staff sobre una alerta (no la genera el sistema)."""

    status: AlertStatus
    action: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    author: str = Field(min_length=1, max_length=80)


class AlertAction(BaseModel):
    action_id: str
    alert_id: str
    status: AlertStatus
    status_label: str
    action: str | None
    note: str | None
    author: str
    created_at: datetime
    source: Literal["staff"] = "staff"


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
    actions: list[AlertAction] = []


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
    tone: Tone = "muted"
    change_label: str | None = None


class ModelSnapshot(BaseModel):
    """Resumen del MODELO para el equipo en la fecha (solo si hay modelo aprobado)."""

    available: bool
    model_type: Literal["injury", "recovery", "readiness"] = "injury"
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
    readiness: ModelSnapshot | None = None
    # Jugadores en "Atención" para mañana en algún modelo aprobado (enlace a Predicciones).
    model_highlights: int = 0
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


class LoadMetric(BaseModel):
    """Una métrica de carga con nombre explícito, valor ya formateado y su definición."""

    key: str
    label: str
    value: float | None
    value_text: str
    detail: str | None
    help: str


class LoadSummary(BaseModel):
    daily_load: float | None
    day_state: str | None = None
    day_state_label: str | None = None
    load_7d: MetricReading
    load_7d_known_days: int | None = None
    load_7d_usual: float | None = None
    load_7d_usual_weeks: int | None = None
    load_7d_vs_usual_ratio: float | None = None
    load_28d_weekly_mean: float | None = None
    load_28d_known_days: int | None = None
    metrics: list[LoadMetric] = []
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


class SummaryItem(BaseModel):
    """Una frase del resumen con su procedencia (no se mezclan lógicas)."""

    source: Literal["seguimiento", "prediccion", "contexto"]
    text: str
    tone: Tone


class FollowUpSummary(BaseModel):
    """Resumen del seguimiento generado desde datos (determinista, sin LLM)."""

    what: list[SummaryItem]
    why: str | None
    tomorrow: SummaryItem | None
    tomorrow_items: list[SummaryItem] = []
    checks: list[str]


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
    summary: FollowUpSummary | None = None


class RangePoint(BaseModel):
    value: float | None
    usual: float | None
    low: float | None
    high: float | None


class SeriesPoint(BaseModel):
    date: date
    daily_load: float | None  # None = carga desconocida (sin dato), no 0
    day_state: str | None = None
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
    kind: Literal[
        "session",
        "match",
        "rest",
        "no_data",
        "alert",
        "complaint",
        "illness",
        "episode_start",
        "prediction",
        "staff_action",
    ]
    title: str
    detail: str
    tone: Literal["neutral", "attention", "priority"]
    # Procedencia: dato registrado, regla de seguimiento, modelo o nota MANUAL del staff.
    source: Literal["dato", "seguimiento", "modelo", "staff"] = "dato"
    date_to: date | None = None  # para tramos agrupados (varios días sin dato / descanso)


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
    value: float | None = None
    value_text: str | None = None
    effect_label: str = ""  # "Aumenta la estimación" / "Reduce la estimación"


ModelType = Literal["injury", "recovery", "readiness"]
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
    prediction_text: str | None = None
    percentile_text: str | None = None
    percentile_note: str | None = None


class PredictionPoint(BaseModel):
    date: date  # día en que se hace la predicción (t)
    score: float
    percentile: int | None
    level: str
    # Resultado real del día al que se refiere (recuperación: t+1). None = desconocido.
    observed_outcome: bool | None = None


class HistoryExplanation(BaseModel):
    what: str
    y_axis: str
    percentile: str
    event: str
    horizon: str


class PredictionHistory(BaseModel):
    """Histórico de predicciones REALES (solo modelo aprobado) con los eventos reales."""

    model_type: ModelType
    status: ModelStatus
    available: bool
    points: list[PredictionPoint]
    events: list[date]
    event_label: str
    method_note: str | None = None
    explanation: HistoryExplanation | None = None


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


class MethodologyItem(BaseModel):
    label: str
    value: str


class ModelCard(BaseModel):
    """Tarjeta de la página Predicciones: lenguaje sencillo delante, métricas detrás."""

    key: Literal["monitoring", "recovery", "readiness", "injury"]
    title: str
    question: str
    kind: Literal["estadistico", "machine_learning"]
    status: Literal["active", "approved", "experimental", "rejected", "none"]
    status_label: str
    available_for_use: bool
    predicts: str
    horizon: str | None
    data_used: str
    output: str
    validation_plain: str | None
    reason: str | None
    limitations: list[str]
    methodology: list[MethodologyItem]


class PredictionsOverview(BaseModel):
    intro: str
    cards: list[ModelCard]
    gps_note: str | None


class RankingFactor(BaseModel):
    label: str
    value_text: str | None
    direction: Literal["up", "down"]


class RankingRow(BaseModel):
    """Un jugador en el ranking de un modelo APROBADO (prioridad predictiva)."""

    player_id: str
    player_code: str
    player_name: str
    photo_url: str | None
    position_label: str | None
    team_name: str
    level: Literal["low", "moderate", "elevated", "insufficient_data"]
    level_label: str
    percentile: int | None
    data_coverage: Literal["high", "medium", "low"] | None
    data_coverage_label: str | None
    factors: list[RankingFactor]


class PredictionRanking(BaseModel):
    """Ranking de un modelo para un equipo y fecha. Vacío si el modelo no está aprobado."""

    model_type: ModelType
    title: str
    question: str
    status: ModelStatus
    status_label: str
    available: bool
    reason: str | None
    date: date
    horizon_label: str
    rows: list[RankingRow]
    counts: dict[str, int]
