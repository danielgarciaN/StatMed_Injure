"""Vocabulario de producto centralizado (todo lo que podría cambiar tras validar con
el fisioterapeuta está aquí, no repartido por el código ni por el frontend).

Importante: SoccerMon no contiene disponibilidad (Disponible / Modificado / Parcial /
No disponible / RTP). Lo único observable es lo que la jugadora reporta, así que el
"estado" que mostramos se limita a eso y no inventa una disponibilidad.
"""

CONDITION_LABELS = {
    "complaint_major": "Molestia importante reportada",
    "complaint_minor": "Molestia leve reportada",
    "illness": "Síntomas de enfermedad",
    "no_issues": "Sin incidencias reportadas",
}

ATTENTION_LABELS = {
    "priority": "Prioridad",
    "attention": "Atención",
    "normal": "Normal",
    "no_data": "Sin datos recientes",
}

# Métricas de bienestar en el orden en que se enseñan.
WELLNESS_METRICS = [
    "readiness",
    "fatigue",
    "soreness",
    "sleep_quality",
    "sleep_duration_h",
    "stress",
    "mood",
]
# Ítems 1-5 que forman la "puntuación de bienestar" (media simple).
WELLNESS_SCORE_ITEMS = ["fatigue", "mood", "sleep_quality", "soreness", "stress"]

NOT_AVAILABLE = [
    "GPS y carga externa (distancias, sprints, aceleraciones)",
    "Frecuencia cardiaca",
    "Tests físicos (CMJ, fuerza, movilidad, asimetrías)",
    "Disponibilidad oficial y proceso de vuelta a la competición (RTP)",
    "Diagnóstico médico de las lesiones",
]

LIMITATIONS = [
    "Las molestias son autorreportadas por las jugadoras (dolor leve o importante por zona); "
    "no son diagnósticos médicos.",
    "Solo 15 de las 50 jugadoras reportaron alguna molestia y casi todas son del Equipo A.",
    "Uno de cada tres jugadora-días no tiene cuestionario de bienestar: sin dato no hay señal.",
    "Las reglas de señales y alertas son heurísticas de producto, no umbrales clínicos validados.",
    "Datos de dos equipos femeninos noruegos (2020-2021): no se pueden generalizar sin más.",
]

MODEL_LABELS = {
    "baseline_prevalencia": "Baseline: misma probabilidad para todas",
    "baseline_lesion_reciente": "Baseline: molestia reciente",
    "baseline_regla_monitorizacion": "Baseline: señales de monitorización",
    "baseline_carga_acwr": "Baseline: carga reciente/habitual (ACWR)",
    "regresion_logistica": "Regresión logística",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient boosting",
}

MODEL_CAUTIONS = [
    "Es un experimento evaluado, no un diagnóstico ni una probabilidad de lesión.",
    "Muestra pequeña: 30 inicios de episodio en 10 jugadoras.",
    "Cohorte única (dos equipos femeninos noruegos, 2020-2021): resultados no generalizables.",
    "El objetivo son molestias autorreportadas, condicionadas por quién responde al cuestionario.",
]


def player_name(player_code: str) -> str:
    return f"Jugadora {player_code}"
