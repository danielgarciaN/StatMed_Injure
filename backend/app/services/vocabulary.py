"""Vocabulario de producto centralizado (todo lo que podría cambiar tras validar con
el fisioterapeuta está aquí, no repartido por el código ni por el frontend).

Copy del producto: masculino genérico ("jugador"). Los datos científicos de SoccerMon
proceden de futbolistas femeninas; eso se indica en la documentación de datos.

Importante: SoccerMon no contiene disponibilidad (Disponible / Modificado / Parcial /
No disponible / RTP). Lo único observable es lo que el jugador reporta, así que el
"estado" que mostramos se limita a eso y no inventa una disponibilidad.

Aquí solo hay ETIQUETAS. Ninguna cifra ni conclusión sobre los datos: esas se calculan.
"""

# Estado del día (Gold ``day_state``). Sin dato NO es descanso ni carga 0 ni lesión.
DAY_STATE_LABELS = {
    "match": "Partido",
    "training": "Entrenamiento",
    "injured": "Molestia reportada, sin sesión",
    "ill": "Enfermedad reportada, sin sesión",
    "team_rest": "Descanso del equipo",
    "no_data": "Sin dato (el equipo entrenó)",
}
DAY_STATE_HELP = (
    "Partido / Entrenamiento: hay sesión registrada. Descanso del equipo: ni él ni la "
    "plantilla registraron sesión. Sin dato: el equipo entrenó y él no registró nada; puede "
    "haber descansado, entrenado sin registrarlo o hecho otro trabajo, así que su carga se "
    "trata como desconocida (no como 0)."
)
# Definiciones de las métricas de carga (iguales para todos los jugadores).
LOAD_HELP = {
    "load_7d": (
        "Suma de RPE × minutos de las sesiones registradas en los últimos 7 días. Los días "
        "sin dato no suman 0: se indica cuántos días tienen dato."
    ),
    "load_7d_usual": (
        "Referencia individual: media de sus semanas previas (12 semanas) que tienen al menos "
        "6 días con dato y ningún día con molestia reportada. Así una baja, una lesión o un "
        "periodo sin registros no hunden la referencia."
    ),
    "load_7d_vs_usual_ratio": (
        "Carga de los últimos 7 días ÷ carga semanal habitual. 1,00 = igual que su referencia."
    ),
    "load_28d_weekly_mean": (
        "Media diaria de los últimos 28 días (incluida la semana actual) × 7. No es la "
        "referencia individual: es el contexto del último mes."
    ),
    "ratio_7_28": (
        "Ratio agudo:crónico 7:28 = media diaria de 7 días ÷ media diaria de 28 días. Incluye "
        "la semana actual en ambos lados; no es la comparación con su referencia individual."
    ),
}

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
    "readiness": {
        "low": "Normal",
        "moderate": "Seguimiento",
        "elevated": "Atención",
        "insufficient_data": "Datos insuficientes",
    },
}
MODEL_TITLES = {
    "injury": "Modelo de lesión",
    "recovery": "Recuperación prevista",
    "readiness": "Disposición prevista",
}
MODEL_QUESTIONS = {
    "recovery": "¿Cómo puede responder el jugador mañana?",
    "readiness": "¿Cómo de preparado puede sentirse para entrenar mañana?",
    "injury": "¿Hay patrones recientes parecidos a los que precedieron lesiones?",
}
# Estado del modelo de lesión (congelado hasta tener más datos). Texto único en toda la app.
INJURY_MODEL_STATEMENT = (
    "Los experimentos actuales encuentran cierta señal, pero todavía no existe evidencia "
    "suficiente para utilizar el modelo de lesión como herramienta operativa. Se reevaluará "
    "al incorporar más episodios y mayor cobertura de datos."
)
MODEL_WHAT_IT_DOES = {
    "injury": (
        "Analiza el histórico reciente del jugador y estima si su patrón actual se parece a "
        "los que precedieron molestias en los datos de entrenamiento."
    ),
    "recovery": (
        "El modelo analiza cómo ha respondido el jugador anteriormente a cargas y estados "
        "similares e intenta anticipar si mañana puede presentar mayor dolor muscular de lo "
        "habitual."
    ),
    "readiness": (
        "El modelo combina bienestar, carga reciente y GPS para estimar cómo de preparado "
        "puede sentirse el jugador mañana. Solo estima días con sesión GPS."
    ),
}
MODEL_STATUS_LABELS = {
    "approved": "Aprobado",
    "experimental": "Experimental · no disponible para uso operativo",
    "rejected": "Experimental · no validado para uso operativo",
    "none": "No disponible",
}
COVERAGE_LABELS = {"high": "Alta", "medium": "Media", "low": "Baja"}
HISTORY_EVENT_LABELS = {
    "injury": "Inicio de molestia",
    # Se marca en el día de la predicción (t): el resultado real es el del día siguiente.
    "recovery": "Al día siguiente: más dolor muscular de lo habitual",
    "readiness": "Al día siguiente: menor disposición de lo habitual",
}
_PERCENTILE_AXIS = (
    "Eje vertical: percentil de la estimación (0–100) frente a las estimaciones de "
    "validación. 100 = entre las más altas. No es una probabilidad."
)
HISTORY_EXPLANATION = {
    "recovery": {
        "what": (
            "Cada punto muestra lo que el modelo estimó ese día sobre el dolor muscular del "
            "jugador al día siguiente."
        ),
        "event": "Los marcadores rojos indican cuándo ocurrió realmente el evento previsto.",
        "y_axis": _PERCENTILE_AXIS,
        "percentile": (
            "Evento real: al día siguiente el jugador marcó más dolor muscular de lo habitual "
            "para él (valor ≤ habitual − 1 desviación, con sus 28 días previos). El marcador "
            "se coloca en el día de la predicción para comparar predicción(t) con "
            "resultado(t+1)."
        ),
        "horizon": "Horizonte: 1 día.",
    },
    "readiness": {
        "what": (
            "Cada punto muestra lo que el modelo estimó ese día sobre la disposición para "
            "entrenar del jugador al día siguiente."
        ),
        "event": "Los marcadores rojos indican cuándo ocurrió realmente el evento previsto.",
        "y_axis": _PERCENTILE_AXIS,
        "percentile": (
            "Evento real: al día siguiente el jugador marcó menor disposición de lo habitual "
            "para él (valor ≤ habitual − 1 desviación). Solo hay estimación en días con GPS."
        ),
        "horizon": "Horizonte: 1 día.",
    },
}
PREDICTION_TEXT = {
    "recovery": {
        "elevated": (
            "Mayor dolor muscular de lo habitual mañana (entre las estimaciones más altas)."
        ),
        "moderate": "Dolor muscular de mañana algo por encima de lo habitual.",
        "low": "Sin más dolor muscular de lo habitual previsto para mañana.",
        "insufficient_data": "Sin estimación fiable: cobertura de datos limitada.",
    },
    "readiness": {
        "elevated": "Menor disposición para entrenar de lo habitual mañana (entre las más altas).",
        "moderate": "Disposición de mañana algo por debajo de lo habitual.",
        "low": "Sin descenso de disposición previsto para mañana.",
        "insufficient_data": "Sin estimación fiable: cobertura de datos limitada.",
    },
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
    "gate_rejected": INJURY_MODEL_STATEMENT,
    "artifact_missing": "El modelo aprobado no está disponible en este entorno.",
    "no_output_recovery": (
        "Sin predicción hoy: el jugador no respondió el cuestionario de hoy y el modelo "
        "necesita su estado de hoy para estimar el de mañana."
    ),
    "no_output_readiness": (
        "Sin predicción hoy: este modelo necesita el cuestionario de hoy y una sesión con GPS."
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
