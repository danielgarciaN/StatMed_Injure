"""Reglas de señales y alertas: configurables, versionadas y documentadas.

IMPORTANTE: son **heurísticas de producto**, no umbrales validados clínicamente.
Sirven para ordenar a quién conviene revisar; no predicen lesiones. Si se cambia un
valor, hay que subir ``RULES_VERSION`` (se guarda con cada señal y alerta).
"""

from src.utils.config import VALID_RANGES

RULES_VERSION = "2026.11-v1"

# "Rango habitual" que se enseña en pantalla: valor habitual ± RANGE_K desviaciones
# personales (calculadas con sus 28 días anteriores).
RANGE_K = 1.0

# Bienestar (todas las escalas: más alto = mejor). Se señala cuando el valor de hoy
# queda POR DEBAJO de lo habitual en más de ATTENTION_K desviaciones personales.
ATTENTION_K = 2.0
PRIORITY_K = 3.0
# ...o cuando lleva STREAK_FOR_PRIORITY reportes seguidos fuera de su rango.
STREAK_FOR_PRIORITY = 3
# Dos reportes separados por más de estos días no forman racha.
STREAK_MAX_GAP_DAYS = 3

# Carga semanal (suma 7 días) frente a sus semanas previas.
LOAD_ATTENTION_K = 2.0
LOAD_PRIORITY_K = 3.0

# Una alerta sube a prioridad si coinciden al menos estas señales el mismo día.
MULTI_SIGNAL_PRIORITY = 3

# La app considera "vigente" una alerta durante estos días (hoy incluido).
ALERT_ACTIVE_DAYS = 3
# Sin sesión ni cuestionario en estos días -> estado "sin datos recientes".
NO_DATA_DAYS = 7

LEVEL_ORDER = {"attention": 1, "priority": 2}

# Etiquetas para el staff (sin jerga estadística).
METRIC_LABELS = {
    "fatigue": "Fatiga",
    "mood": "Estado de ánimo",
    "readiness": "Disposición para entrenar",
    "sleep_duration_h": "Horas de sueño",
    "sleep_quality": "Calidad del sueño",
    "soreness": "Dolor muscular",
    "stress": "Estrés",
    "load_7d_sum": "Carga semanal",
}
METRIC_SCALES = {
    "fatigue": "1-5 (5 = muy fresca)",
    "mood": "1-5 (5 = muy buen ánimo)",
    "readiness": "1-10 (10 = lista para entrenar)",
    "sleep_duration_h": "horas",
    "sleep_quality": "1-5 (5 = muy buena)",
    "soreness": "1-5 (5 = sin dolor)",
    "stress": "1-5 (5 = relajada)",
    "load_7d_sum": "UA (RPE x minutos)",
}
BODY_AREA_LABELS = {
    "head_neck": "cabeza/cuello",
    "left_shoulder": "hombro izquierdo",
    "right_shoulder": "hombro derecho",
    "left_arm": "brazo izquierdo",
    "right_arm": "brazo derecho",
    "left_elbow": "codo izquierdo",
    "right_elbow": "codo derecho",
    "left_hand": "mano izquierda",
    "right_hand": "mano derecha",
    "chest": "pecho",
    "stomach_back": "abdomen/espalda",
    "groin_hip": "ingle/cadera",
    "left_thigh": "muslo izquierdo",
    "right_thigh": "muslo derecho",
    "left_knee": "rodilla izquierda",
    "right_knee": "rodilla derecha",
    "left_leg": "pierna izquierda",
    "right_leg": "pierna derecha",
    "left_foot": "pie izquierdo",
    "right_foot": "pie derecho",
}
SEVERITY_LABELS = {"minor": "leve", "major": "importante"}
SYMPTOM_LABELS = {
    "soar throat": "dolor de garganta",
    "headache": "dolor de cabeza",
    "fever": "fiebre",
    "coughing": "tos",
    "nausea": "náuseas",
    "other": "otros",
}


def product_catalog() -> dict:
    """Reglas y vocabulario que el pipeline publica para que la API no los duplique."""
    return {
        "rules": {
            "version": RULES_VERSION,
            "range_k": RANGE_K,
            "attention_k": ATTENTION_K,
            "priority_k": PRIORITY_K,
            "streak_for_priority": STREAK_FOR_PRIORITY,
            "load_attention_k": LOAD_ATTENTION_K,
            "load_priority_k": LOAD_PRIORITY_K,
            "multi_signal_priority": MULTI_SIGNAL_PRIORITY,
            "alert_active_days": ALERT_ACTIVE_DAYS,
            "no_data_days": NO_DATA_DAYS,
        },
        "metrics": {
            name: {
                "label": label,
                "scale": METRIC_SCALES[name],
                # En bienestar, más alto = mejor. En carga no hay "mejor": se vigila el exceso.
                "higher_is_better": name != "load_7d_sum",
                "min": VALID_RANGES.get(name, (0, None))[0],
                "max": VALID_RANGES.get(name, (0, None))[1],
            }
            for name, label in METRIC_LABELS.items()
        },
        "body_areas": BODY_AREA_LABELS,
        "severities": SEVERITY_LABELS,
        "symptoms": SYMPTOM_LABELS,
    }
