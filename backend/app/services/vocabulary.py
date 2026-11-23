"""Vocabulario de producto centralizado (todo lo que podría cambiar tras validar con
el fisioterapeuta está aquí, no repartido por el código ni por el frontend).

Copy del producto: masculino genérico ("jugador"). Los datos científicos de SoccerMon
proceden de futbolistas femeninas; eso se indica en la documentación de datos.

Importante: SoccerMon no contiene disponibilidad (Disponible / Modificado / Parcial /
No disponible / RTP). Lo único observable es lo que el jugador reporta, así que el
"estado" que mostramos se limita a eso y no inventa una disponibilidad.

Aquí solo hay ETIQUETAS. Ninguna cifra ni conclusión sobre los datos: esas se calculan.
"""

CONDITION_LABELS = {
    "complaint_major": "Molestia importante",
    "complaint_minor": "Molestia leve",
    "illness": "Síntomas de enfermedad",
    "no_issues": "Sin incidencias",
}

ATTENTION_LABELS = {
    "priority": "Prioridad",
    "attention": "Revisar",
    "normal": "Normal",
    "no_data": "Sin datos recientes",
}

POSITION_LABELS = {
    "POR": "Portero",
    "DFC": "Defensa central",
    "LD": "Lateral derecho",
    "LI": "Lateral izquierdo",
    "MCD": "Mediocentro defensivo",
    "MC": "Mediocentro",
    "MP": "Mediapunta",
    "EXT": "Extremo",
    "DC": "Delantero centro",
}
FOOT_LABELS = {"right": "Derecha", "left": "Izquierda", "both": "Ambas"}

PREDICTION_LEVEL_LABELS = {"elevated": "Elevado", "usual": "Habitual"}
PREDICTION_REASONS = {
    "no_experiment": "Todavía no hay un experimento de modelo cargado.",
    "quality_gate_not_passed": (
        "Ningún modelo ha superado a las reglas simples en la validación; "
        "no se muestran predicciones."
    ),
    "artifact_missing": "El modelo aprobado no está disponible en este entorno.",
    "no_output": "Sin predicción para este jugador en esta fecha.",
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
    "Ficha del jugador (foto, posición, edad, altura, peso, pierna dominante)",
]

MODEL_LABELS = {
    "baseline_prevalencia": "Baseline: misma probabilidad para todos",
    "baseline_lesion_reciente": "Baseline: molestia reciente",
    "baseline_regla_monitorizacion": "Baseline: señales de monitorización",
    "baseline_carga_acwr": "Baseline: carga reciente/habitual (ACWR)",
    "regresion_logistica": "Regresión logística",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient boosting",
}


def player_name(player_code: str, display_name: str | None = None) -> str:
    """Nombre visible: el del club si existe; si no, el código anonimizado."""
    return display_name or f"Jugador {player_code}"
