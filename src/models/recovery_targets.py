"""Targets de RECUPERACIÓN (segunda línea de ML, distinta de la lesión).

Pregunta: con los datos hasta el día t, ¿cómo responderá el jugador mañana (t+1)?

Cada target se construye de tres formas para no elegir un umbral arbitrario:

    scale     umbral fijo de la escala (p. ej. dolor muscular <= 2 de 5)
    personal  mañana >= 1 variación personal por debajo de su habitual (media y desviación
              de SUS 28 días anteriores a t+1, es decir, solo datos <= t)  -> z(t+1) <= -1
    pctl      mañana en su 20 % más bajo: valor(t+1) <= percentil 20 de sus valores
              hasta t (mínimo 10 respuestas)

La ETIQUETA mira t+1; las variables de entrada solo usan datos <= t. Si el jugador no
respondió el cuestionario en t+1 no hay etiqueta (la fila se excluye, no se asume 0).

Todas las escalas: más alto = mejor. "wellness" = media de fatiga, ánimo, calidad del
sueño, dolor muscular y estrés (1-5).
"""

import numpy as np
import pandas as pd

WELLNESS_ITEMS = ["fatigue", "mood", "sleep_quality", "soreness", "stress"]
TARGETS = {
    # nombre -> (variable, umbral de escala, etiqueta)
    "high_soreness_next_day": ("soreness", 2.0, "Dolor muscular alto mañana"),
    "low_readiness_next_day": ("readiness", 5.0, "Disposición baja mañana"),
    "high_fatigue_next_day": ("fatigue", 2.0, "Fatiga alta mañana"),
    "wellness_drop_next_day": ("wellness_index", 2.6, "Bienestar bajo mañana"),
}
DEFINITIONS = ("scale", "personal", "pctl")
WINDOW, MIN_REPORTS, Z_CUT, PCTL = 28, 10, -1.0, 0.20
STD_FLOOR = {"soreness": 0.5, "fatigue": 0.5, "readiness": 1.0, "wellness_index": 0.3}


def _personal_stats(value: pd.Series, keys: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Media, desviación y percentil 20 de los valores ANTERIORES a cada día."""
    previous = value.groupby(keys, sort=False).shift(1)
    grouped = previous.groupby(keys, sort=False)
    mean = grouped.rolling(WINDOW, min_periods=MIN_REPORTS).mean().reset_index(level=0, drop=True)
    std = grouped.rolling(WINDOW, min_periods=MIN_REPORTS).std().reset_index(level=0, drop=True)
    pctl = grouped.expanding(min_periods=MIN_REPORTS).quantile(PCTL).reset_index(level=0, drop=True)
    return mean, std, pctl


def add_recovery_targets(days: pd.DataFrame) -> pd.DataFrame:
    """Añade ``<target>__<definición>`` (1/0, nulo si no hay etiqueta) para t+1."""
    days = days.sort_values(["player_id", "date"]).reset_index(drop=True).copy()
    keys = days["player_id"]
    days["wellness_index"] = days[WELLNESS_ITEMS].mean(axis=1, skipna=False)
    next_date = days.groupby(keys)["date"].shift(-1)
    consecutive = (next_date - days["date"]).dt.days == 1
    for target, (variable, threshold, _) in TARGETS.items():
        value = days[variable]
        mean, std, pctl = _personal_stats(value, keys)
        std = np.maximum(std, STD_FLOOR[variable])
        z = (value - mean) / std
        # Estado de HOY frente a lo suyo (variable de entrada, solo datos <= t).
        days[f"{variable}_z_today"] = z
        labels = {
            "scale": (value <= threshold).astype(float),
            "personal": (z <= Z_CUT).astype(float).where(z.notna()),
            "pctl": (value <= pctl).astype(float).where(pctl.notna()),
        }
        for definition, label in labels.items():
            label = label.where(value.notna())
            nxt = label.groupby(keys).shift(-1).where(consecutive)
            days[f"{target}__{definition}"] = nxt
    return days


def profile_targets(days: pd.DataFrame, at_risk: pd.Series) -> list[dict]:
    """Tabla comparativa de viabilidad: observaciones, positivos, estabilidad..."""
    rows = []
    base = days[at_risk]
    semester = (
        base["date"].dt.year.astype(str) + "-S" + (1 + (base["date"].dt.month > 6)).astype(str)
    )
    for target, (_, _, label) in TARGETS.items():
        for definition in DEFINITIONS:
            column = f"{target}__{definition}"
            labelled = base[column].notna()
            y = base.loc[labelled, column]
            by_semester = y.groupby(semester[labelled]).mean()
            rows.append(
                {
                    "target": target,
                    "label": label,
                    "definition": definition,
                    "candidate_days": int(len(base)),
                    "observations": int(labelled.sum()),
                    "missing_label_share": round(float(1 - labelled.mean()), 3),
                    "positives": int(y.sum()),
                    "prevalence": round(float(y.mean()), 4) if len(y) else None,
                    "players": int(base.loc[labelled, "player_id"].nunique()),
                    "players_with_positives": int(
                        base.loc[labelled & (base[column] == 1), "player_id"].nunique()
                    ),
                    # Estabilidad: coeficiente de variación de la prevalencia por semestre.
                    "prevalence_cv_semesters": round(
                        float(by_semester.std() / by_semester.mean()), 3
                    )
                    if len(by_semester) > 1 and by_semester.mean() > 0
                    else None,
                    "prevalence_by_semester": {
                        k: round(float(v), 4) for k, v in by_semester.items()
                    },
                }
            )
    return rows
