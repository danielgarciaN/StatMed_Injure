"""Motor de alertas: una alerta por jugador y día que agrupa sus señales.

Las alertas NO existen en el dataset: son una SALIDA del sistema.

    datos (Gold) -> métricas derivadas -> referencia individual -> SEÑALES -> ALERTA

Cada alerta es un objeto estructurado:
    alert_id, player_id, date, level, categories, n_signals, title, context
y sus señales (tabla ``signals``) llevan métrica, valor actual, valor habitual, cambio,
sentido y fecha de inicio. Todos los textos se construyen con esos datos; ninguno es
una conclusión escrita a mano. El estado de revisión (pendiente / revisada / descartada)
se guarda aparte (tabla ``alert_reviews``): toda alerta nace pendiente.
"""

import pandas as pd

from src.monitoring import config
from src.monitoring.metric_definitions import DEFINITIONS

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

ALERT_COLUMNS = [
    "alert_id",
    "player_id",
    "team_id",
    "date",
    "level",
    "categories",
    "n_signals",
    "title",
    "explanation",
    "context",
    "rules_version",
]


def format_number(value: float, decimals: int = 1) -> str:
    """Formato español: coma decimal y punto de millar."""
    if pd.isna(value):
        return "s/d"
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "§").replace(".", ",").replace("§", ".")


def format_date(value) -> str:
    stamp = pd.Timestamp(value)
    return f"{stamp.day} {MONTHS[stamp.month - 1]} {stamp.year}"


def format_areas(detail: str) -> str:
    areas, _, severity = detail.partition("|")
    labels = [
        config.BODY_AREA_LABELS.get(area, area.replace("_", " ")) for area in areas.split(";")
    ]
    text = ", ".join(labels)
    if severity:
        text += f" ({config.SEVERITY_LABELS.get(severity, severity)})"
    return text


def format_symptoms(detail: str) -> str:
    return ", ".join(config.SYMPTOM_LABELS.get(item, item) for item in detail.split(";"))


def explain_signal(signal) -> str:
    """Frase para el staff construida solo con los datos de la señal."""
    since = format_date(signal.since_date)
    if signal.signal_type == "complaint_reported":
        text = f"Molestia reportada: {format_areas(signal.detail)}."
        if signal.streak > 1:
            text += f" Episodio abierto desde el {since}."
        return text
    if signal.signal_type == "illness_reported":
        return f"Síntomas de enfermedad reportados: {format_symptoms(signal.detail)}."
    if signal.signal_type == "recent_complaint":
        days = int(signal.value)
        return f"Última molestia hace {days} {'día' if days == 1 else 'días'} ({since})."
    if signal.signal_type == "readiness_low":
        return (
            f"Disposición para entrenar en {format_number(signal.value)} de 10 "
            f"(regla de seguimiento: revisar con {config.READINESS_LOW} o menos)."
        )

    if signal.signal_type == "load_above_usual":
        ratio = signal.value / signal.usual if signal.usual else None
        text = (
            f"Carga de los últimos 7 días ({format_number(signal.value, 0)} UA) por encima de "
            f"su carga semanal habitual ({format_number(signal.usual, 0)} UA"
            + (f"; {format_number(ratio, 2)} × su referencia" if ratio else "")
            + f"; rango {format_number(signal.usual_low, 0)}–"
            + f"{format_number(signal.usual_high, 0)} UA)."
        )
        if signal.streak > 1:
            text += f" Por encima desde el {since}."
        return text

    unit = " h" if signal.metric == "sleep_duration_h" else ""
    # El texto describe el ESTADO ("más dolor muscular"), no el movimiento del número.
    state = DEFINITIONS[signal.metric].worse_state
    text = (
        f"{state[0].upper()}{state[1:]} de lo habitual: {format_number(signal.value)}{unit} "
        f"en su escala {DEFINITIONS[signal.metric].scale_text} "
        f"(habitual {format_number(signal.usual)}{unit}, rango "
        f"{format_number(signal.usual_low)}–{format_number(signal.usual_high)}{unit})."
    )
    if signal.streak > 1:
        text += f" {signal.streak} registros seguidos fuera de rango, desde el {since}."
    return text


def explain_signals(signals: pd.DataFrame) -> pd.DataFrame:
    """Añade a cada señal su explicación en español."""
    signals = signals.copy()
    signals["explanation"] = [explain_signal(signal) for signal in signals.itertuples()]
    return signals


def _categories(signals: pd.DataFrame) -> list[str]:
    present = set(signals["category"])
    return [category for category in config.CATEGORY_ORDER if category in present]


def _title(categories: list[str]) -> str:
    return " + ".join(config.CATEGORY_LABELS[category] for category in categories)


def _context(row) -> str:
    """Datos de contexto (sin juicio clínico). Solo se escriben los que existen."""
    parts = []
    if pd.notna(row.load_7d_sum):
        text = f"Carga últimos 7 días: {format_number(row.load_7d_sum, 0)} UA"
        if pd.notna(row.load_7d_known_days) and row.load_7d_known_days < 7:
            text += f" ({int(row.load_7d_known_days)} de 7 días con dato)"
        if pd.notna(row.load_7d_usual):
            text += f"; carga semanal habitual {format_number(row.load_7d_usual, 0)} UA"
        parts.append(text + ".")
    if row.in_injury_episode and not row.injury_reported:
        parts.append("Episodio de molestias abierto.")
    elif (
        pd.notna(row.days_since_last_injury)
        and config.RECENT_COMPLAINT_DAYS < row.days_since_last_injury <= config.FOLLOW_UP_DAYS
    ):
        parts.append(
            f"En seguimiento: última molestia hace {int(row.days_since_last_injury)} días."
        )
    if pd.notna(row.questionnaire_completed_7d):
        parts.append(
            f"Cuestionario completado {int(row.questionnaire_completed_7d)} de "
            f"{int(row.questionnaire_expected_7d)} días."
        )
    if row.team_match_day:
        parts.append("Día de partido del equipo.")
    return " ".join(parts)


def build_alerts(
    signals: pd.DataFrame,
    player_days: pd.DataFrame,
    features: pd.DataFrame,
    players: pd.DataFrame,
) -> pd.DataFrame:
    if signals.empty:
        return pd.DataFrame(columns=ALERT_COLUMNS)
    signals = signals.copy()
    signals["_rank"] = signals["level"].map(config.LEVEL_ORDER)

    context_source = player_days[
        ["player_id", "date", "in_injury_episode", "injury_reported", "team_match_day"]
    ].merge(
        features[
            [
                "player_id",
                "date",
                "load_7d_sum",
                "load_7d_known_days",
                "load_7d_usual",
                "days_since_last_injury",
                "questionnaire_completed_7d",
                "questionnaire_expected_7d",
            ]
        ],
        on=["player_id", "date"],
    )
    codes = players.set_index("player_id")["player_code"]

    rows = []
    for (player_id, date), group in signals.groupby(["player_id", "date"], sort=True):
        if set(group["signal_type"]) <= config.SIGNALS_THAT_NEED_COMPANY:
            continue
        group = group.sort_values("_rank", ascending=False)
        level = "priority" if group["_rank"].max() == 2 else "attention"
        # Las señales "acompañantes" no cuentan para la regla de varias señales a la vez.
        main = ~group["signal_type"].isin(config.SIGNALS_THAT_NEED_COMPANY)
        if main.sum() >= config.MULTI_SIGNAL_PRIORITY:
            level = "priority"
        categories = _categories(group)
        rows.append(
            {
                "alert_id": f"{codes[player_id]}-{pd.Timestamp(date):%Y%m%d}",
                "player_id": player_id,
                "team_id": group["team_id"].iloc[0],
                "date": date,
                "level": level,
                "categories": ";".join(categories),
                "n_signals": len(group),
                "title": _title(categories),
                "explanation": " ".join(group["explanation"]),
            }
        )
    alerts = pd.DataFrame(rows).merge(context_source, on=["player_id", "date"], how="left")
    alerts["context"] = [_context(row) for row in alerts.itertuples()]
    alerts["rules_version"] = config.RULES_VERSION
    return alerts[ALERT_COLUMNS].sort_values(["date", "player_id"]).reset_index(drop=True)
