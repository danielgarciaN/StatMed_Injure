"""Puerta de calidad v2 — PRERREGISTRADA antes de los experimentos de esta iteración.

Se aplica igual a los modelos de lesión y de recuperación. Clasifica cada modelo en:

    APPROVED      -> puede escribir ``model_outputs`` y mostrarse en el producto
    EXPERIMENTAL  -> mejor que el baseline en estimación puntual, sin evidencia suficiente:
                     se documenta y la app dice "Experimental · no disponible para uso operativo"
    REJECTED      -> no mejora al baseline o empeora la carga de falsas alertas

Criterios (todos frente al MEJOR baseline de la misma tarea, con las mismas filas):

C1 Mejora significativa   IC 95 % (bootstrap por jugador) de la diferencia de PR-AUC > 0
                          en la validación temporal Y en la validación por jugador (LOPO).
                          (Idéntico al criterio único de la puerta v1.)
C2 Estabilidad            PR-AUC del modelo >= baseline en al menos 2 de los 3 periodos
                          temporales con positivos.
C3 Carga de falsas alertas Con el mismo presupuesto de revisión (top 10 %), revisiones por
                          acierto (episodio anticipado en lesión; día positivo en
                          recuperación) <= las del baseline.
C4 Utilidad operativa     Recall al 10 % (por episodio en lesión) >= el del baseline.

APPROVED     = C1 y C2 y C3 y C4
EXPERIMENTAL = no aprobado, PR-AUC puntual > baseline en temporal y LOPO, y C3 y C4
REJECTED     = el resto

No se modifica tras ver resultados. Cualquier cambio exige subir ``GATE_VERSION`` y
documentar el motivo en docs/models/quality_gate.md.
"""

from dataclasses import dataclass

GATE_VERSION = "v2-2026-11-23"
MIN_FOLDS_BETTER = 2
BUDGET_SHARE = 0.10


@dataclass(frozen=True)
class GateInput:
    """Evidencia de un modelo frente al mejor baseline (mismas filas y particiones)."""

    diff_ci_low_temporal: float
    diff_ci_low_lopo: float
    pr_auc_temporal: float
    pr_auc_lopo: float
    baseline_pr_auc_temporal: float
    baseline_pr_auc_lopo: float
    folds_better: int
    reviews_per_hit: float
    baseline_reviews_per_hit: float
    recall_at_budget: float
    baseline_recall_at_budget: float


def evaluate_gate(evidence: GateInput) -> dict:
    c1 = evidence.diff_ci_low_temporal > 0 and evidence.diff_ci_low_lopo > 0
    c2 = evidence.folds_better >= MIN_FOLDS_BETTER
    c3 = evidence.reviews_per_hit <= evidence.baseline_reviews_per_hit
    c4 = evidence.recall_at_budget >= evidence.baseline_recall_at_budget
    better_point = (
        evidence.pr_auc_temporal > evidence.baseline_pr_auc_temporal
        and evidence.pr_auc_lopo > evidence.baseline_pr_auc_lopo
    )
    if c1 and c2 and c3 and c4:
        status = "approved"
    elif better_point and c3 and c4:
        status = "experimental"
    else:
        status = "rejected"
    return {
        "gate_version": GATE_VERSION,
        "status": status,
        "criteria": {
            "C1_mejora_significativa": c1,
            "C2_estabilidad": c2,
            "C3_carga_falsas_alertas": c3,
            "C4_utilidad_operativa": c4,
            "mejor_en_estimacion_puntual": better_point,
        },
    }
