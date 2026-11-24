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

PREDICTION_LEVEL_LABELS = {"low": "Bajo", "moderate": "Moderado", "elevated": "Elevado"}
# Etiquetas de nivel por tipo de modelo (sin lenguaje diagnóstico).
LEVEL_LABELS = {
    "injury": {
        "low": "Bajo",
        "moderate": "Moderado",
        "elevated": "Elevado",
        "insufficient_data": "Datos insuficientes",
    },
    "recovery": {
        "low": "Normal",
        "moderate": "Seguimiento",
        "elevated": "Atención",
        "insufficient_data": "Datos insuficientes",
    },
}
MODEL_TITLES = {"injury": "Modelo de lesión", "recovery": "Recuperación prevista"}
MODEL_WHAT_IT_DOES = {
    "injury": (
        "Analiza el histórico reciente del jugador y estima si su patrón actual se parece a "
        "los que precedieron molestias en los datos de entrenamiento."
    ),
    "recovery": (
        "Con los datos de hoy (cuestionario, carga y contexto), estima si mañana el jugador "
        "estará por debajo de su rango habitual."
    ),
}
MODEL_STATUS_LABELS = {
    "approved": "Aprobado",
    "experimental": "Experimental · no disponible para uso operativo",
    "rejected": "No disponible",
    "none": "No disponible",
}
COVERAGE_LABELS = {"high": "Alta", "medium": "Media", "low": "Baja"}
HISTORY_EVENT_LABELS = {
    "injury": "Inicio de molestia",
    "recovery": "Dolor muscular por debajo de lo habitual",
}
HISTORY_METHOD_NOTE = (
    "Histórico honesto: cada día lo puntuó un modelo reentrenado cada mes solo con datos "
    "anteriores (desde {first_month}); nunca había visto ese día. {comparison}"
)
HISTORY_COMPARISON = {
    True: "En ese histórico ordena mejor que repetir el estado de hoy: PR-AUC {pr_auc} "
    "frente a {baseline} de la persistencia.",
    False: "En ese histórico NO ordena mejor que repetir el estado de hoy: PR-AUC {pr_auc} "
    "frente a {baseline} de la persistencia.",
}
BACKTEST_MODEL_NOTE = {
    "approved": "Percentil del modelo de lesión aprobado en cada día.",
    "experimental": (
        "El modelo de lesión es experimental: no se muestran sus puntuaciones. "
        "Se ven los datos, señales y alertas del seguimiento diario."
    ),
    "rejected": "No hay un modelo de lesión aprobado: se ven los datos, señales y alertas.",
    "none": "No hay un modelo de lesión aprobado: se ven los datos, señales y alertas.",
}
PREDICTION_WHAT_IT_DOES = (
    "Analiza el histórico reciente del jugador y estima si su patrón actual se parece a los "
    "que precedieron molestias en los datos de entrenamiento."
)
PREDICTION_DISCLAIMER = "Estimación basada en patrones históricos. No constituye un diagnóstico."
PREDICTION_REASONS = {
    "no_experiment": "Todavía no hay un experimento de modelo cargado.",
    "quality_gate_not_passed": (
        "El modelo no ha superado a la regla simple de referencia en la validación, así "
        "que no se muestran predicciones operativas. El experimento completo está abajo."
    ),
    "gate_experimental": (
        "Mejora a la referencia en la validación, pero sin evidencia estadística suficiente "
        "(puerta de calidad v2). Se documenta como experimental y no se muestran puntuaciones."
    ),
    "gate_rejected": (
        "No mejora de forma fiable a la referencia en la validación (puerta de calidad v2). "
        "No se muestran predicciones."
    ),
    "artifact_missing": "El modelo aprobado no está disponible en este entorno.",
    "no_output_recovery": (
        "Sin predicción hoy: el jugador no respondió el cuestionario de hoy y el modelo "
        "necesita su estado de hoy para estimar el de mañana."
    ),
    "no_output": (
        "Sin predicción en esta fecha (el modelo no puntúa días con una molestia abierta "
        "ni jugadores sin histórico suficiente)."
    ),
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
    "xgboost": "XGBoost",
}


def player_name(player_code: str, display_name: str | None = None) -> str:
    """Nombre visible: el del club si existe; si no, el código anonimizado."""
    return display_name or f"Jugador {player_code}"
