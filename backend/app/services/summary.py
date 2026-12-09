"""Resumen del seguimiento: responde en < 30 s a cuatro preguntas del fisioterapeuta.

    1. ¿Qué le está pasando?          → hallazgos del SEGUIMIENTO (estadística individual)
    2. ¿Por qué prestarle atención?   → alerta activa (motor de reglas)
    3. ¿Qué podría ocurrir mañana?    → PREDICCIÓN de recuperación (solo modelo aprobado)
    4. ¿Qué debería comprobar?        → aspectos a revisar (nunca órdenes clínicas)

Determinista y testeable: entra un contexto con atributos (métrica, dirección, magnitud,
duración, cobertura) y sale una lista corta de frases. Sin LLM y sin frases escritas para
un jugador concreto. Cada frase lleva su procedencia para no mezclar seguimiento y modelo.
"""

from dataclasses import dataclass, field

from app import schemas
from app.services import language

MAX_FINDINGS = 3
# Aspectos a revisar por tipo de hallazgo (qué comprobar, no qué hacer).
CHECKS = {
    "complaint": "Evolución de la molestia reportada ({areas})",
    "illness": "Síntomas y evolución de la enfermedad reportada",
    "soreness": "Sensaciones musculares y zonas con molestias",
    "fatigue": "Sensación de fatiga y recuperación tras la última sesión",
    "sleep_quality": "Calidad y horas de sueño de los últimos días",
    "sleep_duration_h": "Calidad y horas de sueño de los últimos días",
    "stress": "Estado anímico y posibles factores externos de estrés",
    "mood": "Estado anímico y posibles factores externos de estrés",
    "readiness": "Cómo se siente de cara a la próxima sesión",
    "load": "Contexto del incremento de carga (tipo de sesiones, minutos, partido)",
    "load_gap": "Qué hizo en los días sin registro antes del incremento de carga",
    "questionnaire": "Completar el registro diario (cuestionario y sesiones)",
    "recovery": "Sensaciones musculares tras la sesión de hoy",
    "recent_complaint": "Evolución desde la última molestia reportada",
}


@dataclass
class Finding:
    source: str  # seguimiento | prediccion | contexto
    text: str
    tone: str
    priority: float
    check: str | None = None


@dataclass
class SummaryContext:
    player_id: str
    day: object
    wellness: list[schemas.MetricReading]
    metrics: dict
    load: schemas.LoadSummary
    condition: str
    complaint_areas: list[str]
    active_alert: schemas.Alert | None
    questionnaire: schemas.Questionnaire | None
    recovery: schemas.PlayerPrediction | None
    readiness: schemas.PlayerPrediction | None = None
    streaks: dict[str, int] = field(default_factory=dict)
    range_k: float = 1.0


def _deviation(reading: schemas.MetricReading, range_k: float) -> float | None:
    if reading.raw_change is None or reading.usual_high is None or reading.usual is None:
        return None
    spread = (reading.usual_high - reading.usual) / range_k
    return reading.raw_change / spread if spread > 0 else None


def _monitoring_findings(ctx: SummaryContext) -> list[Finding]:
    findings: list[Finding] = []
    key = (ctx.player_id, ctx.day)
    if ctx.condition.startswith("complaint"):
        areas = ", ".join(ctx.complaint_areas) or "zona no indicada"
        severity = "importante" if ctx.condition == "complaint_major" else "leve"
        findings.append(
            Finding(
                "seguimiento",
                f"Molestia {severity} reportada: {areas}.",
                "unfavorable",
                100,
                CHECKS["complaint"].format(areas=areas),
            )
        )
    if ctx.condition == "illness":
        findings.append(
            Finding(
                "seguimiento",
                "Síntomas de enfermedad reportados.",
                "unfavorable",
                90,
                CHECKS["illness"],
            )
        )
    for reading in ctx.wellness:
        if reading.health_direction != "worsening":
            continue
        definition = ctx.metrics.get(reading.metric)
        if not definition:
            continue
        deviation = _deviation(reading, ctx.range_k)
        streak = ctx.streaks.get(reading.metric, 1)
        text = language.wellness_sentence(definition, streak, *key)
        size = language.magnitude(deviation)
        if size == "marcado" and streak < 2:
            text = text.rstrip(".") + " (cambio marcado)."
        findings.append(
            Finding(
                "seguimiento",
                text,
                "unfavorable",
                50 + 10 * abs(deviation or 0) + 5 * streak,
                CHECKS.get(reading.metric),
            )
        )
    findings += _alert_findings(ctx, findings)
    load = ctx.load
    reading = load.load_7d
    if reading.health_direction == "higher" and load.load_7d_vs_usual_ratio:
        deviation = _deviation(reading, ctx.range_k)
        findings.append(
            Finding(
                "seguimiento",
                language.load_sentence(
                    load.load_7d_vs_usual_ratio, language.magnitude(deviation), *key
                ),
                "unfavorable",
                60 + 10 * abs(deviation or 0),
                CHECKS["load"],
            )
        )
        if load.load_28d_known_days is not None and load.load_28d_known_days < 21:
            findings.append(
                Finding(
                    "contexto",
                    "Hay un periodo previo sin información suficiente para contextualizar "
                    f"del todo el incremento de carga ({load.load_28d_known_days} de 28 días "
                    "con dato).",
                    "muted",
                    20,
                    CHECKS["load_gap"],
                )
            )
    return findings


def _alert_findings(ctx: SummaryContext, present: list[Finding]) -> list[Finding]:
    """Señales de la alerta activa que la lectura de hoy no recoge (otro día de la ventana
    activa o reglas directas: molestia reciente, disposición baja)."""
    alert = ctx.active_alert
    if alert is None:
        return []
    covered = {f.check for f in present}
    suffix = "" if alert.date == ctx.day else f" (registro del {alert.date:%d/%m})"
    findings = []
    for signal in alert.signals:
        kind = signal.signal_type
        if kind in ("recent_complaint", "readiness_low"):
            check = CHECKS["recent_complaint" if kind == "recent_complaint" else "readiness"]
            if check in covered:
                continue
            findings.append(Finding("seguimiento", signal.explanation, "unfavorable", 70, check))
            covered.add(check)
        elif kind in ("complaint_reported", "illness_reported") and alert.date != ctx.day:
            findings.append(
                Finding(
                    "seguimiento",
                    signal.explanation.rstrip(".") + suffix + ".",
                    "unfavorable",
                    80,
                    CHECKS["recent_complaint"],
                )
            )
        elif kind == "wellness_below_usual":
            definition = ctx.metrics.get(signal.metric)
            check = CHECKS.get(signal.metric)
            if not definition or check in covered:
                continue
            text = language.wellness_sentence(definition, signal.streak, ctx.player_id, ctx.day)
            findings.append(
                Finding("seguimiento", text.rstrip(".") + suffix + ".", "unfavorable", 55, check)
            )
            covered.add(check)
    return findings


def _context_findings(ctx: SummaryContext) -> list[Finding]:
    findings = []
    known = ctx.load.load_7d_known_days
    if known is not None and known < 6:
        findings.append(
            Finding(
                "contexto",
                f"Carga de la semana incompleta: {known} de 7 días con dato; no se compara "
                "con su referencia.",
                "muted",
                15,
            )
        )
    q = ctx.questionnaire
    if q is not None and q.expected and q.completed / q.expected < 0.6:
        findings.append(
            Finding(
                "contexto",
                f"Cuestionario respondido {q.completed} de {q.expected} días: la lectura de "
                "bienestar tiene cobertura limitada.",
                "muted",
                18,
                CHECKS["questionnaire"],
            )
        )
    return findings


RECOVERY_TEXT = {
    "elevated": (
        "El modelo de recuperación sitúa la estimación de dolor muscular de mañana entre las "
        "más altas (percentil {p}).",
        "Para mañana, el modelo de recuperación prevé una respuesta muscular desfavorable "
        "(percentil {p}).",
    ),
    "moderate": (
        "El modelo de recuperación estima para mañana un dolor muscular algo superior a lo "
        "habitual (percentil {p}).",
    ),
    "low": ("El modelo de recuperación no anticipa más dolor muscular de lo habitual mañana.",),
    "insufficient_data": (
        "No hay datos suficientes para estimar la recuperación de mañana (cobertura limitada).",
    ),
}


READINESS_TEXT = {
    "elevated": (
        "El modelo de disposición sitúa la estimación de mañana entre las más altas de "
        "disposición baja respecto a lo habitual (percentil {p}).",
        "Para mañana, el modelo de disposición estima una disposición para entrenar más baja "
        "de lo habitual (percentil {p}).",
    ),
    "moderate": (
        "El modelo de disposición estima para mañana una disposición algo por debajo de lo "
        "habitual (percentil {p}).",
    ),
    "low": ("El modelo de disposición no anticipa un descenso de la disposición mañana.",),
    "insufficient_data": (
        "No hay datos suficientes para estimar la disposición de mañana (cobertura limitada).",
    ),
}
PREDICTION_FINDINGS = {
    "recovery": (RECOVERY_TEXT, "recovery"),
    "readiness": (READINESS_TEXT, "readiness"),
}


def _prediction_finding(
    ctx: SummaryContext, prediction: schemas.PlayerPrediction | None, kind: str
) -> Finding | None:
    if prediction is None or not prediction.available or prediction.level is None:
        return None
    if prediction.output_date is not None and prediction.output_date != ctx.day:
        return None
    texts, check_key = PREDICTION_FINDINGS[kind]
    text = language.pick(texts[prediction.level], ctx.player_id, ctx.day, kind).format(
        p=prediction.percentile
    )
    tone = {"elevated": "unfavorable", "moderate": "unfavorable"}.get(prediction.level, "neutral")
    if prediction.level == "insufficient_data":
        tone = "muted"
    check = CHECKS[check_key] if prediction.level in ("elevated", "moderate") else None
    return Finding("prediccion", text, tone, 0, check)


def _recovery_finding(ctx: SummaryContext) -> Finding | None:
    return _prediction_finding(ctx, ctx.recovery, "recovery")


def _why(alert: schemas.Alert | None) -> str | None:
    if alert is None:
        return None
    level = "prioridad" if alert.level == "priority" else "revisión"
    changes = "cambio detectado" if alert.n_signals == 1 else "cambios detectados"
    categories = ", ".join(label.lower() for label in alert.category_labels)
    return f"Alerta de {level}: {alert.n_signals} {changes} ({categories}) · {alert.status_label}."


def build_summary(ctx: SummaryContext) -> schemas.FollowUpSummary:
    monitoring = sorted(_monitoring_findings(ctx), key=lambda f: -f.priority)
    context = sorted(_context_findings(ctx), key=lambda f: -f.priority)
    primary = [f for f in monitoring if f.source == "seguimiento"][:MAX_FINDINGS]
    secondary = [f for f in monitoring if f.source == "contexto"] + context
    findings = primary + secondary[: max(0, 4 - len(primary))][:1]
    if not primary:
        findings.insert(
            0,
            Finding(
                "seguimiento",
                "Sin cambios relevantes respecto a su referencia en los datos disponibles.",
                "neutral",
                0,
            ),
        )
    tomorrow = _recovery_finding(ctx)
    upcoming = [
        item
        for item in (tomorrow, _prediction_finding(ctx, ctx.readiness, "readiness"))
        if item is not None
    ]
    checks: list[str] = []
    for finding in [*findings, *upcoming]:
        if finding.check and finding.check not in checks:
            checks.append(finding.check)
    return schemas.FollowUpSummary(
        what=[schemas.SummaryItem(source=f.source, text=f.text, tone=f.tone) for f in findings],
        why=_why(ctx.active_alert),
        tomorrow=(
            schemas.SummaryItem(source="prediccion", text=tomorrow.text, tone=tomorrow.tone)
            if tomorrow
            else None
        ),
        tomorrow_items=[
            schemas.SummaryItem(source="prediccion", text=item.text, tone=item.tone)
            for item in upcoming
        ],
        checks=checks[:4],
    )
