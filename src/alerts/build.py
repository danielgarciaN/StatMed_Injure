"""Alertas: una por jugadora y día, agrupando sus señales y explicándolas en español.

Cada alerta responde a: qué se detectó, desde cuándo, valor actual, valor habitual,
tendencia y contexto (carga reciente, molestias, datos que faltan).

El nivel de atención lo genera esta app (no existe en el dataset):
    attention -> "Atención"        priority -> "Prioridad"
"""

import pandas as pd

from src.monitoring import config

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

ALERT_COLUMNS = [
    "alert_id",
    "player_id",
    "team_id",
    "date",
    "level",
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
    """Frase para el staff que describe una señal."""
    since = format_date(signal.since_date)
    if signal.signal_type == "complaint_reported":
        text = f"Molestia reportada por la jugadora: {format_areas(signal.detail)}."
        if signal.streak > 1:
            text += f" Episodio abierto desde el {since}."
        return text
    if signal.signal_type == "illness_reported":
        return f"Síntomas de enfermedad reportados: {format_symptoms(signal.detail)}."
    if signal.signal_type == "recent_complaint":
        days = int(signal.value)
        return (
            f"Molestia reciente: la última fue hace {days} {'día' if days == 1 else 'días'} "
            f"({since}). En estos datos, las 2 semanas posteriores a una molestia son las de "
            "más riesgo de que aparezca otra: conviene revisarla antes de entrenar."
        )
    if signal.signal_type == "readiness_low":
        text = (
            f"Disposición para entrenar baja: {format_number(signal.value)} de 10 "
            f"(umbral {config.READINESS_LOW})"
        )
        if pd.notna(signal.usual):
            text += f"; su valor habitual es {format_number(signal.usual)}"
        return text + "."

    label = config.METRIC_LABELS[signal.metric]
    if signal.signal_type == "load_above_usual":
        text = (
            f"{label} por encima de su rango habitual: {format_number(signal.value, 0)} UA "
            f"frente a {format_number(signal.usual, 0)} UA habituales "
            f"(rango {format_number(signal.usual_low, 0)}-{format_number(signal.usual_high, 0)})."
        )
        if signal.streak > 1:
            text += f" Se mantiene por encima desde el {since}."
        return text

    unit = " h" if signal.metric == "sleep_duration_h" else ""
    text = (
        f"{label} peor que su rango habitual: {format_number(signal.value)}{unit} "
        f"frente a {format_number(signal.usual)}{unit} habituales "
        f"(rango {format_number(signal.usual_low)}-{format_number(signal.usual_high)}; "
        f"escala {config.METRIC_SCALES[signal.metric]})."
    )
    if signal.streak > 1:
        text += f" Fuera de su rango en sus últimos {signal.streak} reportes, desde el {since}."
    return text


def explain_signals(signals: pd.DataFrame) -> pd.DataFrame:
    """Añade a cada señal su explicación en español."""
    signals = signals.copy()
    signals["explanation"] = [explain_signal(signal) for signal in signals.itertuples()]
    return signals


def _title(signals: pd.DataFrame) -> str:
    parts = []
    wellness = signals[signals["signal_type"] == "wellness_below_usual"]
    if len(wellness):
        names = [config.METRIC_LABELS[metric].lower() for metric in wellness["metric"]]
        listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]
        parts.append(f"{listed} peor de lo habitual")
    if (signals["signal_type"] == "load_above_usual").any():
        parts.append("carga semanal por encima de lo habitual")
    if (signals["signal_type"] == "complaint_reported").any():
        parts.append("molestia reportada")
    if (signals["signal_type"] == "illness_reported").any():
        parts.append("síntomas de enfermedad")
    if (signals["signal_type"] == "recent_complaint").any():
        parts.append("molestia reciente")
    if (signals["signal_type"] == "readiness_low").any() and not (
        (wellness["metric"] == "readiness").any()
    ):
        parts.append("disposición baja")
    title = " · ".join(parts)
    return title[:1].upper() + title[1:]


def _context(row) -> str:
    """Contexto que ayuda a interpretar la alerta (no añade juicio clínico)."""
    parts = []
    if pd.notna(row.load_7d_sum):
        text = f"Carga últimos 7 días: {format_number(row.load_7d_sum, 0)} UA"
        if pd.notna(row.load_7d_usual):
            text += f" (habitual {format_number(row.load_7d_usual, 0)} UA)"
        parts.append(text + ".")
    if row.in_injury_episode and not row.injury_reported:
        parts.append("Tiene un episodio de molestias abierto.")
    elif (
        pd.notna(row.days_since_last_injury)
        and config.RECENT_COMPLAINT_DAYS < row.days_since_last_injury <= config.FOLLOW_UP_DAYS
    ):
        parts.append(
            f"En seguimiento: última molestia hace {int(row.days_since_last_injury)} días."
        )
    if pd.notna(row.wellness_missing_7d):
        answered = round((1 - row.wellness_missing_7d) * 7)
        parts.append(f"Cuestionario respondido {answered} de los últimos 7 días.")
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
                "load_7d_usual",
                "days_since_last_injury",
                "wellness_missing_7d",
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
        rows.append(
            {
                "alert_id": f"{codes[player_id]}-{pd.Timestamp(date):%Y%m%d}",
                "player_id": player_id,
                "team_id": group["team_id"].iloc[0],
                "date": date,
                "level": level,
                "n_signals": len(group),
                "title": _title(group),
                "explanation": " ".join(group["explanation"]),
            }
        )
    alerts = pd.DataFrame(rows).merge(context_source, on=["player_id", "date"], how="left")
    alerts["context"] = [_context(row) for row in alerts.itertuples()]
    alerts["rules_version"] = config.RULES_VERSION
    return alerts[ALERT_COLUMNS].sort_values(["date", "player_id"]).reset_index(drop=True)
