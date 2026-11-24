"""Página "Predicciones": tarjetas en lenguaje sencillo construidas con cifras reales.

Las cifras vienen del catálogo del pipeline (``model_overview``), que copia los resultados
de ``models/results``. Aquí solo se redactan; no se evalúa ni se redondea a favor.
"""

from app import schemas
from app.services.language import number
from app.services.vocabulary import INJURY_MODEL_STATEMENT

INTRO = (
    "Los modelos analizan patrones históricos de cada jugador para estimar posibles "
    "respuestas futuras. Son un apoyo al seguimiento y no sustituyen la valoración "
    "profesional. Solo los modelos que superan una puerta de calidad fijada antes de ver "
    "los resultados se usan en la aplicación."
)
STATUS_LABELS = {
    "active": "Siempre activo",
    "approved": "Validado internamente · disponible",
    "experimental": "Experimental · no disponible para uso",
    "rejected": "Experimental · no validado para uso operativo",
    "none": "Sin experimento",
}


def _num(value) -> str:
    return "—" if value is None else number(value, 2)


def monitoring_card() -> schemas.ModelCard:
    return schemas.ModelCard(
        key="monitoring",
        title="Seguimiento estadístico",
        question="¿Qué está ocurriendo ahora?",
        kind="estadistico",
        status="active",
        status_label=STATUS_LABELS["active"],
        available_for_use=True,
        predicts="No predice: compara cada dato de hoy con lo habitual para ese jugador.",
        horizon=None,
        data_used="Cuestionario diario, carga registrada (RPE × minutos) y molestias reportadas.",
        output="Señales y alertas (Revisar / Prioridad) con la explicación de cada cambio.",
        validation_plain=None,
        reason=None,
        limitations=[
            "Sin cuestionario o sin sesiones registradas no hay comparación.",
            "Las reglas son heurísticas de producto, no umbrales clínicos.",
        ],
        methodology=[
            schemas.MethodologyItem(
                label="Referencia individual",
                value=(
                    "Bienestar: sus 28 días previos con respuesta, sin días de molestia. "
                    "Carga: sus semanas previas con al menos 6 días con dato y sin molestias."
                ),
            ),
        ],
    )


def recovery_card(block: dict | None, status: dict) -> schemas.ModelCard:
    state = status.get("status", "none") if block else "none"
    methodology: list[schemas.MethodologyItem] = []
    validation = None
    if block:
        wf = block.get("walk_forward")
        if wf:
            validation = (
                f"En el histórico fuera de muestra ({wf['months']} meses, reentrenando cada "
                "mes solo con el pasado), el modelo ordenó mejor que una referencia simple "
                f"(«mañana igual que hoy») en {wf['months_better']} de {wf['months']} meses."
            )
            methodology += [
                schemas.MethodologyItem(
                    label="Histórico walk-forward · PR-AUC",
                    value=(
                        f"{_num(wf['pr_auc'])} frente a {_num(wf['baseline_pr_auc'])} de la "
                        f"persistencia (IC 95 % de la mejora {_num(wf['diff_ci'][0])} a "
                        f"{_num(wf['diff_ci'][1])}); {wf['rows']} días, "
                        f"{wf['positives']} positivos"
                    ),
                ),
                schemas.MethodologyItem(
                    label="Recall con el 10 % de días revisados",
                    value=(
                        f"{_num(wf['recall_at_10'])} frente a {_num(wf['baseline_recall_at_10'])}"
                    ),
                ),
            ]
        methodology += [
            schemas.MethodologyItem(
                label="Validación temporal / por jugador · PR-AUC",
                value=(
                    f"{_num(block['pr_auc_temporal'])} / {_num(block['pr_auc_lopo'])} frente a "
                    f"{_num(block['baseline_pr_auc_temporal'])} / "
                    f"{_num(block['baseline_pr_auc_lopo'])} de la persistencia"
                ),
            ),
            schemas.MethodologyItem(
                label="Frecuencia del evento",
                value=(
                    f"{number(block['dataset']['prevalence'] * 100)} % de los días "
                    f"({block['dataset']['players']} jugadores)"
                ),
            ),
            schemas.MethodologyItem(
                label="Puerta de calidad",
                value=(
                    "v2 prerregistrada (mejora significativa, estable, sin más falsas alertas "
                    "y útil): " + STATUS_LABELS.get(block["status"], block["status"])
                ),
            ),
        ]
    return schemas.ModelCard(
        key="recovery",
        title="Recuperación prevista · mañana",
        question="¿Cómo podría responder mañana?",
        kind="machine_learning",
        status=state,
        status_label=STATUS_LABELS.get(state, state),
        available_for_use=bool(status.get("available")),
        predicts="Si mañana el jugador marcará más dolor muscular de lo habitual para él.",
        horizon="1 día",
        data_used=(
            "Cuestionario de hoy, bienestar y carga de los últimos 7 días, comparaciones con "
            "su propia referencia e historial de molestias."
        ),
        output=(
            "Normal / Seguimiento / Atención, el percentil de la estimación y los factores que "
            "más la empujan, con su valor."
        ),
        validation_plain=validation,
        reason=None,
        limitations=[
            "Necesita el cuestionario de hoy: sin él no hay estimación.",
            "El percentil ordena jugadores; no es una probabilidad.",
            "Una sola cohorte (dos equipos, 2020–2021) y datos autorreportados.",
        ],
        methodology=methodology,
    )


def readiness_card(block: dict | None, status: dict) -> schemas.ModelCard:
    state = status.get("status", "none") if block else "none"
    methodology: list[schemas.MethodologyItem] = []
    validation = None
    if block:
        wf = block["walk_forward"]
        validation = (
            f"En el histórico fuera de muestra ({wf['months']} meses con GPS, reentrenando cada "
            "mes solo con el pasado), ordenó mejor que una referencia simple en "
            f"{wf['months_better']} de {wf['months']} meses. Añadir GPS mejoró de forma "
            "significativa al mismo modelo sin GPS."
        )
        methodology.append(
            schemas.MethodologyItem(
                label="Histórico walk-forward · PR-AUC",
                value=(
                    f"{_num(wf['pr_auc'])} frente a {_num(wf['baseline_pr_auc'])} de la "
                    f"persistencia; {wf['rows']} días, {wf['positives']} positivos"
                ),
            )
        )
        if block.get("gate"):
            gate = block["gate"]
            methodology.append(
                schemas.MethodologyItem(
                    label="Con GPS frente a sin GPS (temporal / por jugador)",
                    value=(
                        f"{_num(gate['con_gps'][0])} / {_num(gate['con_gps'][1])} frente a "
                        f"{_num(gate['sin_gps'][0])} / {_num(gate['sin_gps'][1])}; IC 95 % de "
                        f"la mejora temporal {_num(gate['diff_ci_temporal'][0])} a "
                        f"{_num(gate['diff_ci_temporal'][1])} (adenda prerregistrada)"
                    ),
                )
            )
    return schemas.ModelCard(
        key="readiness",
        title="Disposición prevista · mañana",
        question="¿Cómo de preparado puede sentirse para entrenar mañana?",
        kind="machine_learning",
        status=state,
        status_label=STATUS_LABELS.get(state, state),
        available_for_use=bool(status.get("available")),
        predicts=(
            "Si mañana el jugador marcará menor disposición para entrenar de lo habitual para "
            "él. No es una predicción de lesión."
        ),
        horizon="1 día",
        data_used="Bienestar, carga reciente y GPS (solo días con sesión GPS).",
        output="Normal / Seguimiento / Atención, percentil y factores con su valor.",
        validation_plain=validation,
        reason=None,
        limitations=[
            "Sin sesión GPS ese día no hay estimación.",
            "Disposición es una respuesta subjetiva: no indica disponibilidad médica.",
            "El percentil ordena jugadores; no es una probabilidad.",
        ],
        methodology=methodology,
    )


def injury_card(block: dict | None, status: dict) -> schemas.ModelCard:
    state = status.get("status", "none") if block else "none"
    methodology: list[schemas.MethodologyItem] = []
    if block:
        methodology = [
            schemas.MethodologyItem(
                label="PR-AUC temporal / por jugador",
                value=(
                    f"{_num(block['pr_auc_temporal'])} / {_num(block['pr_auc_lopo'])} frente a "
                    f"{_num(block['baseline_pr_auc_temporal'])} / "
                    f"{_num(block['baseline_pr_auc_lopo'])} de la regla «molestia reciente»"
                ),
            ),
            schemas.MethodologyItem(
                label="Eventos disponibles",
                value=(
                    f"{block['dataset']['onsets_observed']} inicios de molestia observados en "
                    f"{block['dataset']['players_with_positives']} jugadores"
                ),
            ),
        ]
        if block.get("deephit"):
            methodology.append(
                schemas.MethodologyItem(
                    label="Supervivencia (DeepHit) · C-index",
                    value=(
                        f"{_num(block['deephit']['c_index'])} frente a "
                        f"{_num(block['deephit']['baseline_c_index'])} de la regla simple"
                    ),
                )
            )
    return schemas.ModelCard(
        key="injury",
        title="Modelo de lesión · próximos días",
        question="¿El patrón reciente se parece a patrones que precedieron lesiones?",
        kind="machine_learning",
        status=state,
        status_label=STATUS_LABELS.get(state, state),
        available_for_use=bool(status.get("available")),
        predicts="Si empezará un episodio de molestias en los próximos 7 días. No diagnostica.",
        horizon="7 días",
        data_used="Bienestar, carga, comparaciones personales e historial de molestias.",
        output="Ninguna salida en la aplicación mientras no supere la puerta de calidad.",
        validation_plain=None,
        reason=INJURY_MODEL_STATEMENT if state != "approved" else None,
        limitations=[
            "Muy pocos eventos (molestias autorreportadas, no diagnósticos).",
            "Se mantiene visible como experimento; no se usa para decidir.",
        ],
        methodology=methodology,
    )


def gps_note(block: dict | None) -> str | None:
    if not block or not block.get("targets"):
        return None
    readiness = block["targets"].get("low_readiness_next_day") or {}
    names = {
        "high_soreness_next_day": "dolor muscular",
        "low_readiness_next_day": "disposición",
        "high_fatigue_next_day": "fatiga",
        "wellness_drop_next_day": "bienestar",
    }
    experimental = [
        names.get(t, t) for t, v in block["targets"].items() if v["status"] == "experimental"
    ]
    approved = [names.get(t, t) for t, v in block["targets"].items() if v["status"] == "approved"]
    rejected = [names.get(t, t) for t, v in block["targets"].items() if v["status"] == "rejected"]
    period = readiness.get("date_range") or ["?", "?"]
    text = (
        f"GPS: comparación del mismo modelo con y sin carga externa en los días con GPS "
        f"({readiness.get('rows', '—')} días, {period[0]} a {period[1]}). "
    )
    parts = []
    if approved:
        parts.append(
            f"Mejora de forma demostrable (puerta de calidad superada): {', '.join(approved)}. "
            "En uso como «Disposición prevista» en los días con GPS."
        )
    if experimental:
        parts.append(
            f"Mejor en estimación puntual, sin significación (experimental): "
            f"{', '.join(experimental)}."
        )
    if rejected:
        parts.append(f"Sin mejora demostrable: {', '.join(rejected)}.")
    if not approved:
        parts.append("No significa que el GPS no sirva: hace falta más periodo para comprobarlo.")
    return text + " ".join(parts)


def build(overview: dict, statuses: dict) -> schemas.PredictionsOverview:
    return schemas.PredictionsOverview(
        intro=INTRO,
        cards=[
            monitoring_card(),
            recovery_card(overview.get("recovery"), statuses.get("recovery", {})),
            readiness_card(overview.get("readiness"), statuses.get("readiness", {})),
            injury_card(overview.get("injury"), statuses.get("injury", {})),
        ],
        gps_note=gps_note(overview.get("gps")),
    )
