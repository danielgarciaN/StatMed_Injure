"""Lenguaje parametrizado y determinista (sin LLM).

Las frases se construyen a partir de ATRIBUTOS (métrica, dirección de estado, magnitud,
duración, confianza), nunca se escriben a mano por jugador. Un pequeño catálogo de
estructuras da variedad natural, y la variante se elige con un hash estable de
(jugador, fecha, clave): el mismo caso produce siempre la misma frase y, por tanto, es
testeable.

La orientación de cada métrica llega del catálogo del pipeline
(``src/monitoring/metric_definitions.py``): aquí no se decide qué es mejor o peor.
"""

import hashlib
from collections.abc import Sequence

# ------------------------------------------------------------------ interpretación


def interpret(definition: dict, raw_change: float | None, outside_range: bool) -> str | None:
    """improving / worsening / stable (bienestar) o higher / lower / stable (carga).

    Debe coincidir con ``src.monitoring.metric_definitions.interpret_change``.
    """
    if raw_change is None:
        return None
    if not outside_range or abs(raw_change) < definition.get("minimal_change", 0):
        return "stable"
    orientation = definition.get("higher_is_better")
    if orientation is None:
        return "higher" if raw_change > 0 else "lower"
    better = raw_change > 0 if orientation else raw_change < 0
    return "improving" if better else "worsening"


def tone(direction: str | None, status: str) -> str:
    """favorable / unfavorable / neutral / muted. Verde = mejor estado, no "número mayor"."""
    if status in ("no_data", "no_reference") or direction is None:
        return "muted"
    if direction == "worsening":
        return "unfavorable"
    if direction == "improving":
        return "favorable"
    if direction == "higher":  # en carga solo se vigila el exceso
        return "unfavorable"
    return "neutral"


def number(value: float, decimals: int = 1) -> str:
    text = f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if decimals and "," in text:
        text = text.rstrip("0").rstrip(",")
    return text


def _units(definition: dict, amount: float) -> str:
    unit = definition.get("unit") or ""
    if unit == "h":
        return f"{number(amount)} h"
    if unit == "UA":
        return f"{number(amount, 0)} UA"
    return f"{number(amount)} {'punto' if round(amount, 1) == 1 else 'puntos'}"


def change_label(definition: dict, raw_change: float | None, direction: str | None) -> str | None:
    """ "Peor · 1,3 puntos", "Mejor · 0,5 h", "Más carga · 900 UA", "Sin cambio relevante"."""
    if raw_change is None or direction is None:
        return None
    if direction == "stable":
        return "Sin cambio relevante"
    words = {"worsening": "Peor", "improving": "Mejor", "higher": "Más", "lower": "Menos"}
    lead = words[direction]
    if direction in ("higher", "lower"):
        lead = f"{lead} carga"
    return f"{lead} · {_units(definition, abs(raw_change))}"


def state_label(definition: dict, direction: str | None, status: str) -> str:
    """Frase de estado: "Más dolor muscular de lo habitual"."""
    if status == "no_data":
        return "Sin respuesta reciente"
    if status == "no_reference":
        return "Sin referencia suficiente"
    if direction in ("worsening", "higher"):
        return _capital(f"{definition['worse_state']} de lo habitual")
    if direction in ("improving", "lower"):
        return _capital(f"{definition['better_state']} de lo habitual")
    return "En su rango habitual"


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


# ------------------------------------------------------------------ magnitud y variantes


def magnitude(deviation: float | None) -> str | None:
    """Magnitud del cambio en desviaciones personales: ligero / moderado / marcado."""
    if deviation is None:
        return None
    size = abs(deviation)
    if size >= 2:
        return "marcado"
    if size >= 1:
        return "moderado"
    return "ligero"


def pick(options: Sequence[str], *key: object) -> str:
    """Variante estable: mismo (jugador, fecha, clave) → misma frase."""
    digest = hashlib.sha256("|".join(str(part) for part in key).encode()).digest()
    return options[digest[0] % len(options)]


STATE_TEMPLATES = (
    "{State} respecto a su referencia habitual.",
    "{State} en comparación con su nivel habitual.",
    "Registra {state} que en sus semanas previas.",
)
STREAK_TEMPLATES = (
    "{State} durante {n} registros seguidos.",
    "{n} registros seguidos con {state} que de costumbre.",
)


def wellness_sentence(definition: dict, streak: int, *key: object) -> str:
    """Frase de una señal de bienestar a partir de sus atributos."""
    state = definition["worse_state"]
    values = {"state": state, "State": _capital(state), "n": streak}
    templates = STREAK_TEMPLATES if streak >= 2 else STATE_TEMPLATES
    return pick(templates, *key, definition["metric_key"]).format(**values)


def load_sentence(ratio: float, magnitude_word: str | None, *key: object) -> str:
    templates = (
        "Carga de los últimos 7 días {size}superior a su referencia individual "
        "({ratio} × su carga semanal habitual).",
        "La carga semanal está {size}por encima de lo habitual para él ({ratio} × su referencia).",
    )
    size = {"marcado": "claramente ", "moderado": "", "ligero": "ligeramente "}.get(
        magnitude_word or "", ""
    )
    return pick(templates, *key, "load").format(size=size, ratio=number(ratio, 2))


# ------------------------------------------------------------------ factores del modelo

_SCALE_SUFFIX = {"/5": ("fatigue", "soreness", "stress", "mood", "sleep_quality")}


def _base_metric(feature: str) -> tuple[str, str]:
    for suffix in ("_z_today", "_7d_vs_usual", "_7d_mean", "_z"):
        if feature.endswith(suffix):
            return feature[: -len(suffix)], suffix
    return feature, ""


def feature_value_text(feature: str, value: float | None, metrics: dict) -> str | None:
    """Valor de una variable del modelo en lenguaje de staff ("RPE hoy 8 / 10").

    Sin valor (p. ej. sin sesión registrada): "Sin dato". El modelo también usa la
    ausencia de dato, por eso el factor puede aparecer igualmente."""
    if value is None:
        return "Sin dato"
    base, suffix = _base_metric(feature)
    definition = metrics.get(base)
    if definition and suffix in ("_z_today", "_z", "_7d_vs_usual"):
        if abs(value) < 0.05:
            return "Igual que lo habitual"
        better = value > 0 if definition.get("higher_is_better", True) else value < 0
        state = definition["better_state"] if better else definition["worse_state"]
        unit = "desv." if suffix != "_7d_vs_usual" else "puntos"
        window = " (7 días)" if suffix == "_7d_vs_usual" else ""
        return _capital(f"{state} que lo habitual{window} · {number(abs(value))} {unit}")
    if definition:
        top = definition.get("scale_max")
        unit = definition.get("unit")
        mean = " (media 7 días)" if suffix == "_7d_mean" else ""
        if unit == "h":
            return f"{number(value)} h{mean}"
        return f"{number(value)} / {number(top, 0)}{mean}" if top else f"{number(value)}{mean}"
    if feature.startswith("rpe"):
        return f"{number(value)} / 10"
    if "minutes" in feature:
        return f"{number(value, 0)} min"
    if feature == "team_match_day":
        return "Sí" if value >= 0.5 else "No"
    if feature in ("acwr", "monotony_7d", "hsr_acwr"):
        return number(value, 2)
    if feature.endswith("_z"):
        return f"{number(value)} desv. respecto a lo habitual"
    if "load" in feature or feature.startswith(("atl", "ctl", "strain")):
        return f"{number(value, 0)} UA"
    if feature.startswith(("days_since", "past_injury", "injury_days")):
        return number(value, 0)
    return number(value)


def percentile_text(percentile: int | None) -> str | None:
    """Explica el percentil en una frase sencilla (sin presentarlo como probabilidad)."""
    if percentile is None:
        return None
    top = max(100 - percentile, 1)
    if percentile >= 50:
        return (
            f"Esta estimación está entre el {top} % de valores más elevados que produjo el "
            "modelo durante su validación."
        )
    return (
        "Esta estimación está en la mitad baja de los valores que produjo el modelo durante "
        "su validación."
    )


def percentile_note(percentile: int | None) -> str | None:
    if percentile is None:
        return None
    return f"No significa un {percentile} % de probabilidad."
