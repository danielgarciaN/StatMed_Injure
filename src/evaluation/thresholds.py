"""Umbrales de revisión propuestos desde la práctica de fisioterapia, contrastados con SoccerMon.

Pregunta que responde: los umbrales que un fisio/PF usaría en el día a día (carga semanal,
ACWR, monotonía, días sin descanso, sueño, dolor muscular...), ¿marcan días tras los que
aparecen más molestias en estos datos?

Método (mismo conjunto que el experimento de ML, ver ``src/models/dataset.py``):
- Unidad: jugadora-día en riesgo (fuera de un episodio, con >= 28 días de histórico y los
  7 días siguientes observados).
- Desenlace: empieza un episodio de molestias en (t, t+7].
- Para cada regla: % de días marcados, tasa de inicio de molestias con y sin la regla y
  **riesgo relativo (RR)** con IC 95 % por bootstrap **por jugadora** (los días de una
  misma jugadora no son independientes).

No es un modelo predictivo ni un umbral clínico validado: es una comprobación honesta de
reglas prácticas. Ejecutar:  python -m src.evaluation.thresholds
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.demo import real_only
from src.models.dataset import PRIMARY_HORIZON, build_model_table, modelling_rows  # noqa: E402
from src.utils.config import DATA_DIR, ROOT  # noqa: E402

RESULTS_PATH = ROOT / "models" / "results" / "thresholds.json"
FIGURE_PATH = ROOT / "docs" / "methodology" / "img" / "umbrales_riesgo_relativo.png"
N_BOOT = 2000
SEED = 7


@dataclass(frozen=True)
class Rule:
    key: str
    group: str
    label: str
    threshold: str
    rationale: str


# Umbrales que propondría un fisio/PF, con su origen. Ninguno se ajusta mirando el resultado.
RULES = [
    # --- Carga interna (sRPE = RPE x minutos) ---
    Rule(
        "acwr_high",
        "Carga",
        "Pico de carga: ACWR > 1,5",
        "ACWR 7:28 > 1,5",
        "Zona de 'pico' de Gabbett (2016); muy criticada (Impellizzeri 2020), se prueba igual",
    ),
    Rule(
        "acwr_low",
        "Carga",
        "Infracarga: ACWR < 0,8",
        "ACWR 7:28 < 0,8",
        "Parte baja de la 'zona óptima' 0,8-1,3 de Gabbett",
    ),
    Rule(
        "week_jump",
        "Carga",
        "Subida semanal > 15 %",
        "carga 7 d > 1,15 x semana anterior",
        "Regla práctica del 10-15 % semanal (Piggott 2009; Gabbett 2016)",
    ),
    Rule(
        "monotony_high",
        "Carga",
        "Monotonía > 2,0",
        "media / desviación de 7 d > 2,0",
        "Umbral de Foster (1998) asociado a enfermedad y sobreentrenamiento",
    ),
    Rule(
        "strain_p90",
        "Carga",
        "Strain en el 10 % más alto del equipo",
        "strain 7 d > P90 equipo",
        "Foster (1998): carga semanal x monotonía",
    ),
    Rule(
        "load_p90",
        "Carga",
        "Carga semanal en el 10 % más alto del equipo",
        "carga 7 d > P90 de su equipo",
        "Referencia de grupo (percentil), no universal",
    ),
    Rule(
        "load_personal",
        "Carga",
        "Carga semanal > habitual + 2 variaciones",
        "z carga semanal > 2",
        "Regla individual que ya usa la app",
    ),
    # --- Descanso y exposición ---
    Rule(
        "no_rest_7",
        "Descanso",
        "Sin día de descanso en 7 días",
        "7 días seguidos con sesión",
        "Práctica habitual: al menos 1 día libre por microciclo",
    ),
    Rule(
        "sessions_6",
        "Descanso",
        ">= 6 sesiones en 7 días",
        "sesiones 7 d >= 6",
        "Densidad de exposición alta",
    ),
    Rule(
        "long_session",
        "Exposición",
        "Sesión > 120 min en la semana",
        "duración máx. 7 d > 120",
        "Duración por encima de un partido + calentamiento",
    ),
    Rule(
        "hard_sessions_3",
        "Intensidad",
        ">= 3 sesiones muy duras (RPE >= 8) en 7 días",
        "nº sesiones RPE >= 8 en 7 d >= 3",
        "Acumulación de alta intensidad sin recuperación",
    ),
    Rule(
        "return_after_break",
        "Exposición",
        "Vuelta tras >= 10 días sin entrenar",
        "1ª semana tras pausa >= 10 d",
        "Reincorporación: re-exposición brusca a la carga",
    ),
    # --- Bienestar (escalas: más alto = mejor) ---
    Rule(
        "sleep_low",
        "Bienestar",
        "Sueño < 7 h (media 7 días)",
        "horas de sueño 7 d < 7",
        "Milewski (2014): < 8 h asociado a más lesiones en deportistas jóvenes",
    ),
    Rule(
        "soreness_low",
        "Bienestar",
        "Dolor muscular alto hoy (<= 2 de 5)",
        "soreness <= 2",
        "Escala 1-5 (5 = sin dolor)",
    ),
    Rule(
        "fatigue_low",
        "Bienestar",
        "Fatiga alta hoy (<= 2 de 5)",
        "fatigue <= 2",
        "Escala 1-5 (5 = muy fresca)",
    ),
    Rule(
        "readiness_low",
        "Bienestar",
        "Disposición baja (<= 5 de 10)",
        "readiness <= 5",
        "Escala 1-10",
    ),
    Rule("stress_low", "Bienestar", "Estrés alto (<= 2 de 5)", "stress <= 2", "Escala 1-5"),
    Rule(
        "wellness_drop",
        "Bienestar",
        "Bienestar por debajo de su habitual (2 variaciones)",
        "algún z de fatiga/dolor/disposición <= -2",
        "Regla individual que ya usa la app",
    ),
    Rule(
        "no_reports",
        "Adherencia",
        ">= 4 cuestionarios sin responder en 7 días",
        "sin responder 7 d >= 4",
        "Ausencia de información: no se puede vigilar",
    ),
    # --- Historial ---
    Rule(
        "recent_injury",
        "Historial",
        "Molestia reportada en las últimas 4 semanas",
        "días con molestia 28 d > 0",
        "Lesión previa = factor de riesgo más consistente",
    ),
    Rule(
        "prior_episode",
        "Historial",
        "Algún episodio previo de molestias",
        "episodios previos >= 1",
        "Historial de lesión",
    ),
]


def _extra_features(days: pd.DataFrame, sessions: pd.DataFrame) -> pd.DataFrame:
    """Métricas de descanso/intensidad que no están en las features de monitorización.

    Todas usan solo datos <= t.
    """
    days = days.sort_values(["player_id", "date"]).copy()
    by = days.groupby("player_id", sort=False)

    # Racha de días seguidos con sesión (se reinicia con un día sin sesión).
    has = days["has_session"].astype(int)
    reset = (has == 0).groupby(days["player_id"]).cumsum()
    days["consecutive_session_days"] = has.groupby([days["player_id"], reset]).cumsum()

    days["load_prev_7d_sum"] = by["daily_load"].transform(
        lambda s: s.shift(7).rolling(7, min_periods=7).sum()
    )

    per_day = sessions.groupby(["player_id", "date"]).agg(
        max_minutes=("duration_min", "max"),
        hard_sessions=("rpe", lambda r: int((r >= 8).sum())),
    )
    days = days.merge(per_day.reset_index(), on=["player_id", "date"], how="left")
    days[["max_minutes", "hard_sessions"]] = days[["max_minutes", "hard_sessions"]].fillna(0)
    by = days.groupby("player_id", sort=False)
    days["max_minutes_7d"] = by["max_minutes"].transform(lambda s: s.rolling(7, 1).max())
    days["hard_sessions_7d"] = by["hard_sessions"].transform(lambda s: s.rolling(7, 1).sum())

    # Vuelta tras pausa: la sesión actual o alguna de los últimos 7 días llegó tras >= 10 días
    # sin sesión.
    last = days["date"].where(days["has_session"]).groupby(days["player_id"]).ffill()
    prev_last = last.groupby(days["player_id"]).shift(1)
    gap = (days["date"] - prev_last).dt.days
    comeback = days["has_session"] & (gap >= 10)
    days["return_after_break_7d"] = (
        comeback.astype(int).groupby(days["player_id"]).transform(lambda s: s.rolling(7, 1).max())
    )
    return days[
        [
            "player_id",
            "date",
            "consecutive_session_days",
            "load_prev_7d_sum",
            "max_minutes_7d",
            "hard_sessions_7d",
            "return_after_break_7d",
        ]
    ]


def flag_rules(rows: pd.DataFrame) -> pd.DataFrame:
    """Una columna booleana por regla. Un dato nulo nunca marca la regla."""
    team_p90 = rows.groupby("team_id")[["load_7d_sum", "strain_7d"]].transform(
        lambda s: s.quantile(0.9)
    )
    z_wellness = rows[["fatigue_z", "soreness_z", "readiness_z"]]
    f = pd.DataFrame(index=rows.index)
    f["acwr_high"] = rows["acwr"] > 1.5
    f["acwr_low"] = rows["acwr"] < 0.8
    f["week_jump"] = (rows["load_prev_7d_sum"] > 0) & (
        rows["load_7d_sum"] > 1.15 * rows["load_prev_7d_sum"]
    )
    f["monotony_high"] = rows["monotony_7d"] > 2.0
    f["strain_p90"] = rows["strain_7d"] > team_p90["strain_7d"]
    f["load_p90"] = rows["load_7d_sum"] > team_p90["load_7d_sum"]
    f["load_personal"] = rows["load_7d_z"] > 2
    f["no_rest_7"] = rows["consecutive_session_days"] >= 7
    f["sessions_6"] = rows["sessions_7d"] >= 6
    f["long_session"] = rows["max_minutes_7d"] > 120
    f["hard_sessions_3"] = rows["hard_sessions_7d"] >= 3
    f["return_after_break"] = rows["return_after_break_7d"] >= 1
    f["sleep_low"] = rows["sleep_duration_h_7d_mean"] < 7
    f["soreness_low"] = rows["soreness"] <= 2
    f["fatigue_low"] = rows["fatigue"] <= 2
    f["readiness_low"] = rows["readiness"] <= 5
    f["stress_low"] = rows["stress"] <= 2
    f["wellness_drop"] = (z_wellness <= -2).any(axis=1)
    f["no_reports"] = rows["wellness_missing_7d"] >= 4 / 7 - 1e-9  # proporción de 7 días
    f["recent_injury"] = rows["injury_days_28d"] > 0
    f["prior_episode"] = rows["past_injury_count"] >= 1
    return f.fillna(False).astype(bool)


def relative_risk(flag: np.ndarray, y: np.ndarray, player: np.ndarray, rng) -> dict:
    """RR = tasa con la regla / tasa sin ella, con IC 95 % por bootstrap de jugadoras."""
    players, inverse = np.unique(player, return_inverse=True)
    k = len(players)
    # Conteos por jugadora: (días marcados, positivos marcados, días no marcados, positivos no).
    counts = np.zeros((k, 4))
    np.add.at(counts[:, 0], inverse, flag)
    np.add.at(counts[:, 1], inverse, flag & y)
    np.add.at(counts[:, 2], inverse, ~flag)
    np.add.at(counts[:, 3], inverse, (~flag) & y)

    def rr(c):
        n1, e1, n0, e0 = c
        if n1 == 0 or n0 == 0 or e0 == 0:
            return np.nan
        return (e1 / n1) / (e0 / n0)

    total = counts.sum(axis=0)
    boots = np.array([rr(counts[rng.integers(0, k, k)].sum(axis=0)) for _ in range(N_BOOT)])
    boots = boots[np.isfinite(boots)]
    n1, e1, n0, e0 = total
    return {
        "days_flagged": int(n1),
        "share_flagged": float(n1 / (n1 + n0)),
        "onsets_flagged": int(e1),
        "rate_flagged": float(e1 / n1) if n1 else None,
        "rate_not_flagged": float(e0 / n0) if n0 else None,
        "rr": None if np.isnan(rr(total)) else float(rr(total)),
        "rr_ci95": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        if len(boots) > 100
        else None,
        "players_flagged_with_onset": int((counts[:, 1] > 0).sum()),
    }


def distribution(rows: pd.DataFrame) -> dict:
    """Percentiles de referencia por equipo (para anclar los números en estos datos)."""
    columns = {
        "load_7d_sum": "Carga semanal (UA)",
        "acwr": "ACWR",
        "monotony_7d": "Monotonía",
        "strain_7d": "Strain",
        "sessions_7d": "Sesiones en 7 días",
        "minutes_7d": "Minutos en 7 días",
        "rpe_mean_7d": "RPE medio 7 días",
        "sleep_duration_h_7d_mean": "Horas de sueño (media 7 d)",
        "consecutive_session_days": "Días seguidos con sesión",
    }
    out = {}
    for team, group in rows.groupby("team_id"):
        out[team] = {
            name: {
                "label": label,
                **{f"p{q}": float(group[name].quantile(q / 100)) for q in (10, 25, 50, 75, 90, 95)},
            }
            for name, label in columns.items()
        }
    return out


RECENCY_BANDS = [(1, 7), (8, 14), (15, 28), (29, 60), (61, None)]


def recency(rows: pd.DataFrame, y: np.ndarray) -> list[dict]:
    """Tasa de inicio de molestias según los días desde la última molestia reportada."""
    since = rows["days_since_last_injury"]
    out = [{"band": "Nunca ha reportado molestias", "mask": since.isna()}]
    for lo, hi in RECENCY_BANDS:
        name = f"{lo}-{hi} días" if hi else f"Más de {lo - 1} días"
        out.append({"band": name, "mask": (since >= lo) & (since <= (hi or np.inf))})
    result = []
    for band in out:
        mask = band["mask"].to_numpy()
        n, k = int(mask.sum()), int(y[mask].sum())
        result.append(
            {
                "band": band["band"],
                "days": n,
                "onsets": k,
                "rate": k / n if n else None,
                "players": int(rows.loc[mask, "player_id"].nunique()),
            }
        )
    return result


def stratified(flags: pd.DataFrame, y: np.ndarray, player: np.ndarray, rng) -> list[dict]:
    """RR de cada regla SOLO en días sin molestia en las 4 semanas previas.

    Comprueba si una regla aporta algo más allá del historial reciente (confusión).
    """
    mask = ~flags["recent_injury"].to_numpy()
    out = []
    for rule in RULES:
        if rule.group == "Historial":
            continue
        stats = relative_risk(flags[rule.key].to_numpy()[mask], y[mask], player[mask], rng)
        out.append(
            {
                "key": rule.key,
                "label": rule.label,
                "rr": stats["rr"],
                "rr_ci95": stats["rr_ci95"],
                "onsets_flagged": stats["onsets_flagged"],
            }
        )
    return out


def plot(results: list[dict]) -> None:
    shown = [r for r in results if r["rr"] and r["rr_ci95"] and r["rr_ci95"][0] > 0]
    shown.sort(key=lambda r: r["rr"])
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(shown) + 1.2))
    ys = np.arange(len(shown))
    colors = ["#017cbf" if r["rr_ci95"][0] > 1 else "#9aa7b5" for r in shown]
    for y, r, c in zip(ys, shown, colors, strict=True):
        ax.plot(r["rr_ci95"], [y, y], color=c, lw=2)
        ax.plot(r["rr"], y, "o", color=c, ms=6)
    ax.axvline(1, color="#5d6f84", lw=1, ls="--")
    ax.set_yticks(ys, [r["label"] for r in shown], fontsize=9)
    ax.set_xscale("log")
    ax.set_xlabel("Riesgo relativo de inicio de molestias en 7 días (escala log, IC 95 %)")
    ax.set_title("Umbrales de fisio contrastados con SoccerMon", loc="left", fontsize=11)
    ax.text(
        0,
        -0.12 - 0.5 / len(shown),
        "Azul: IC 95 % por encima de 1. Se omiten reglas con IC que llega a 0 (muy pocos casos).",
        transform=ax.transAxes,
        fontsize=8,
        color="#5d6f84",
    )
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    FIGURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE_PATH, dpi=150)
    plt.close(fig)


def main() -> None:
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    sessions = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_sessions.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))

    table = build_model_table(days, features, episodes)
    table = table.merge(_extra_features(days, sessions), on=["player_id", "date"], how="left")
    rows = modelling_rows(table, PRIMARY_HORIZON)
    flags = flag_rules(rows)
    y = rows["target"].to_numpy(dtype=bool)
    player = rows["player_id"].to_numpy()
    rng = np.random.default_rng(SEED)

    results = []
    for rule in RULES:
        stats = relative_risk(flags[rule.key].to_numpy(), y, player, rng)
        results.append({**rule.__dict__, **stats})
        print(
            f"{rule.label:55s} marcados {stats['share_flagged']:6.1%}  "
            f"RR {stats['rr'] if stats['rr'] is not None else float('nan'):5.2f}  "
            f"IC {stats['rr_ci95']}"
        )

    # Combinaciones que un fisio miraría juntas.
    combos = {
        "recent_injury+load_flag": (
            "Molestia reciente + algún aviso de carga",
            flags["recent_injury"]
            & flags[["acwr_high", "week_jump", "load_p90", "load_personal"]].any(axis=1),
        ),
        "recent_injury+wellness_flag": (
            "Molestia reciente + bienestar bajo",
            flags["recent_injury"]
            & flags[["soreness_low", "fatigue_low", "readiness_low", "wellness_drop"]].any(axis=1),
        ),
        "load_flag+wellness_flag": (
            "Aviso de carga + bienestar bajo (sin molestia reciente)",
            ~flags["recent_injury"]
            & flags[["acwr_high", "week_jump", "load_p90", "load_personal"]].any(axis=1)
            & flags[["soreness_low", "fatigue_low", "readiness_low", "wellness_drop"]].any(axis=1),
        ),
    }
    combo_results = []
    for key, (label, flag) in combos.items():
        stats = relative_risk(flag.to_numpy(), y, player, rng)
        combo_results.append({"key": key, "label": label, **stats})
        print(f"[combo] {label:47s} marcados {stats['share_flagged']:6.1%}  RR {stats['rr']}")

    summary = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "outcome": f"inicio de episodio de molestias en los próximos {PRIMARY_HORIZON} días",
        "rows": int(len(rows)),
        "positives": int(y.sum()),
        "players": int(rows["player_id"].nunique()),
        "base_rate": float(y.mean()),
        "bootstrap": {"unit": "jugadora", "n": N_BOOT, "seed": SEED},
        "rules": results,
        "combinations": combo_results,
        "recency": recency(rows, y),
        "rules_without_recent_injury": stratified(flags, y, player, rng),
        "reference_percentiles": distribution(rows),
    }
    RESULTS_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    plot(results)
    print(f"\nBase: {len(rows)} jugadora-días, {int(y.sum())} positivos ({y.mean():.2%}).")
    print(f"-> {RESULTS_PATH.relative_to(ROOT)} · {FIGURE_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
