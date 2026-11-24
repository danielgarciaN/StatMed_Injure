"""Definición central de cada métrica: escala, orientación y vocabulario.

Única fuente de verdad. El pipeline la publica en el catálogo y la API la usa para
interpretar cada cambio. La dirección **nunca** se decide en el frontend.

Escalas verificadas (iteración 5) con los datos de SoccerMon:
- Valores observados: fatiga, ánimo, calidad del sueño, dolor muscular y estrés en 1–5;
  disposición en 1–10; horas de sueño entre 3 y 12.
- Orientación (más alto = mejor estado en TODAS):
  - las siete correlacionan positivamente entre sí (Spearman 0,07–0,61);
  - el día después de un partido bajan, dentro de cada jugador, la disposición (−0,72), la
    fatiga (−0,19) y el dolor muscular (−0,15);
  - tras más carga el día anterior, bajan fatiga, disposición y dolor (ρ ≈ −0,15).
  Por tanto, en el cuestionario "5 = sin dolor", "5 = muy fresco" y "5 = relajado".

``worse_state`` / ``better_state`` describen el ESTADO real (p. ej. "más dolor muscular"),
no el movimiento del número.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class MetricDefinition:
    metric_key: str
    display_name: str
    scale_min: float | None
    scale_max: float | None
    # True: más alto = mejor estado. None: sin orientación de salud (carga).
    higher_is_better: bool | None
    unit: str
    description: str
    scale_text: str
    worse_state: str  # "más dolor muscular"
    better_state: str  # "menos dolor muscular"
    # Cambio mínimo que se considera relevante en la escala original (para "estable").
    minimal_change: float
    # Sustantivo con artículo para frases ("la calidad del sueño").
    noun: str


WELLNESS = (
    MetricDefinition(
        metric_key="fatigue",
        display_name="Fatiga",
        scale_min=1,
        scale_max=5,
        higher_is_better=True,
        unit="",
        description="Fatiga percibida. 1 = muy cansado, 5 = muy fresco.",
        scale_text="1–5 (5 = muy fresco)",
        worse_state="más fatiga",
        better_state="menos fatiga",
        minimal_change=0.5,
        noun="la fatiga",
    ),
    MetricDefinition(
        metric_key="soreness",
        display_name="Dolor muscular",
        scale_min=1,
        scale_max=5,
        higher_is_better=True,
        unit="",
        description="Dolor muscular percibido. 1 = mucho dolor, 5 = sin dolor.",
        scale_text="1–5 (5 = sin dolor)",
        worse_state="más dolor muscular",
        better_state="menos dolor muscular",
        minimal_change=0.5,
        noun="el dolor muscular",
    ),
    MetricDefinition(
        metric_key="stress",
        display_name="Estrés",
        scale_min=1,
        scale_max=5,
        higher_is_better=True,
        unit="",
        description="Estrés percibido. 1 = muy estresado, 5 = muy relajado.",
        scale_text="1–5 (5 = relajado)",
        worse_state="más estrés",
        better_state="menos estrés",
        minimal_change=0.5,
        noun="el estrés",
    ),
    MetricDefinition(
        metric_key="mood",
        display_name="Estado de ánimo",
        scale_min=1,
        scale_max=5,
        higher_is_better=True,
        unit="",
        description="Estado de ánimo. 1 = muy bajo, 5 = muy bueno.",
        scale_text="1–5 (5 = muy buen ánimo)",
        worse_state="peor estado de ánimo",
        better_state="mejor estado de ánimo",
        minimal_change=0.5,
        noun="el estado de ánimo",
    ),
    MetricDefinition(
        metric_key="sleep_quality",
        display_name="Calidad del sueño",
        scale_min=1,
        scale_max=5,
        higher_is_better=True,
        unit="",
        description="Calidad del sueño percibida. 1 = muy mala, 5 = muy buena.",
        scale_text="1–5 (5 = muy buena)",
        worse_state="peor calidad del sueño",
        better_state="mejor calidad del sueño",
        minimal_change=0.5,
        noun="la calidad del sueño",
    ),
    MetricDefinition(
        metric_key="sleep_duration_h",
        display_name="Horas de sueño",
        scale_min=3,
        scale_max=14,
        higher_is_better=True,
        unit="h",
        description="Horas dormidas la noche anterior (autorreporte).",
        scale_text="horas",
        worse_state="menos horas de sueño",
        better_state="más horas de sueño",
        minimal_change=0.5,
        noun="las horas de sueño",
    ),
    MetricDefinition(
        metric_key="readiness",
        display_name="Disposición para entrenar",
        scale_min=1,
        scale_max=10,
        higher_is_better=True,
        unit="",
        description=(
            "Cómo de preparado se siente el jugador para entrenar (1–10). Es una respuesta "
            "subjetiva: NO indica disponibilidad médica."
        ),
        scale_text="1–10 (10 = muy dispuesto)",
        worse_state="menor disposición para entrenar",
        better_state="mayor disposición para entrenar",
        minimal_change=1.0,
        noun="la disposición para entrenar",
    ),
)

LOAD = MetricDefinition(
    metric_key="load_7d_sum",
    display_name="Carga últimos 7 días",
    scale_min=0,
    scale_max=None,
    higher_is_better=None,
    unit="UA",
    description=(
        "Suma de la carga registrada (RPE × minutos) de los últimos 7 días. Solo cuentan los "
        "días con carga conocida: un día sin dato no suma 0."
    ),
    scale_text="UA (RPE × minutos)",
    worse_state="más carga",
    better_state="menos carga",
    minimal_change=0.0,
    noun="la carga semanal",
)

DEFINITIONS: dict[str, MetricDefinition] = {d.metric_key: d for d in (*WELLNESS, LOAD)}


def interpret_change(metric: str, raw_change: float | None, outside_range: bool) -> str | None:
    """Del cambio numérico al cambio de ESTADO.

    improving / worsening / stable para bienestar; higher / lower / stable para carga
    (la carga no tiene "mejor"). ``stable`` si el cambio es menor que el mínimo relevante
    y además el valor está dentro de su rango habitual.
    """
    if raw_change is None:
        return None
    definition = DEFINITIONS[metric]
    if not outside_range or abs(raw_change) < definition.minimal_change:
        return "stable"
    if definition.higher_is_better is None:
        return "higher" if raw_change > 0 else "lower"
    better = raw_change > 0 if definition.higher_is_better else raw_change < 0
    return "improving" if better else "worsening"


def state_phrase(metric: str, direction: str) -> str | None:
    """ "más dolor muscular" / "mejor calidad del sueño"… según la dirección de estado."""
    definition = DEFINITIONS[metric]
    if direction in ("worsening", "higher"):
        return definition.worse_state
    if direction in ("improving", "lower"):
        return definition.better_state
    return None


def catalog() -> dict:
    return {key: asdict(definition) for key, definition in DEFINITIONS.items()}
