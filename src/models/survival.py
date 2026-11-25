"""Experimento AVANZADO de supervivencia: DeepHit (time-to-injury), comparación opcional.

    python -m src.models.survival        (~10 min, requiere torch: pip install torch)

Referencia metodológica (no se copian sus resultados): "Time-to-Injury Forecasting in
Elite Female Football: A DeepHit Survival Approach" (SoccerMon; 21 días de histórico,
horizonte 7 días, C-index 0,762 con información de lesiones NO pública).

Formulación:
- Una fila por jugador-día en riesgo (fuera de episodio, con actividad subjetiva, >= 28 días).
- ``time_to_event`` = días hasta el próximo inicio de episodio, máximo 7.
- ``event`` = 1 si el inicio ocurre en (t, t+7] dentro del periodo observado.
- **Censura**: si el periodo observado del jugador termina antes de 7 días sin evento,
  la fila se censura en ese día (no se descarta ni se cuenta como "sin lesión").
- Entrada: 21 días de histórico diario (carga, 7 ítems de bienestar, cuestionario
  respondido, sesión, molestia reportada) + historial (episodios previos, días desde la
  última molestia). Huecos: mediana personal del pasado (causal) + máscara de ausencia.

DeepHit (Lee et al., 2018), riesgo único, tiempo discreto: una red MLP da una
distribución sobre los días 1..7 y "más allá". Pérdida = α·verosimilitud (con censura)
+ (1-α)·ranking (los que se lesionan antes deben tener más riesgo acumulado).

Métricas propias de supervivencia (NO comparables con PR-AUC):
- C-index de Harrell con el riesgo acumulado a 7 días.
- Brier score a 7 días en filas con seguimiento completo (sin censura previa).
"""

import json
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from src.demo import real_only
from src.models.dataset import build_model_table
from src.utils.config import DATA_DIR, ROOT, WELLNESS_VARS

RESULTS = ROOT / "models" / "results"
HORIZON = 7
WINDOW = 21
DAILY = ["daily_load", *WELLNESS_VARS, "wellness_reported", "has_session", "injury_reported"]
CONFIGS = {
    "paper_256_128_64": {"layers": [256, 128, 64], "dropout": 0.2, "alpha": 0.2},
    "pequena_64_32": {"layers": [64, 32], "dropout": 0.2, "alpha": 0.2},
    "pequena_64_32_alpha05": {"layers": [64, 32], "dropout": 0.2, "alpha": 0.5},
}
SIGMA = 0.1
SEED = 7


# --------------------------------------------------------------------- datos
def survival_table(
    days: pd.DataFrame, features: pd.DataFrame, episodes: pd.DataFrame
) -> pd.DataFrame:
    """Filas en riesgo con ``duration`` (1..7) y ``event`` (1/0) y censura correcta."""
    table = build_model_table(days, features, episodes)
    table = table.sort_values(["player_id", "date"]).reset_index(drop=True)
    onsets = episodes.loc[episodes["onset_observed"], ["player_id", "start_date"]]
    next_onset = []
    by_player = onsets.groupby("player_id")["start_date"].apply(lambda s: np.sort(s.to_numpy()))
    for player, group in table.groupby("player_id", sort=False):
        starts = by_player.get(player, np.array([], dtype="datetime64[ns]"))
        dates = group["date"].to_numpy()
        if len(starts) == 0:
            nxt = np.full(len(dates), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
        else:
            index = np.searchsorted(starts, dates, side="right")
            safe = starts[np.minimum(index, len(starts) - 1)]
            nxt = np.where(index < len(starts), safe, np.datetime64("NaT", "ns"))
        next_onset.append(pd.Series(nxt, index=group.index))
    table["next_onset"] = pd.concat(next_onset)
    last_day = table.groupby("player_id")["date"].transform("max")
    to_onset = (table["next_onset"] - table["date"]).dt.days
    to_end = (last_day - table["date"]).dt.days
    table["event"] = ((to_onset >= 1) & (to_onset <= HORIZON) & (to_onset <= to_end)).astype(int)
    table["duration"] = np.where(table["event"] == 1, to_onset, np.minimum(HORIZON, to_end))
    rows = table[table["at_risk"] & (table["duration"] >= 1)].copy()
    rows["duration"] = rows["duration"].astype(int)
    rows["fully_followed"] = (rows["event"] == 1) | (rows["duration"] == HORIZON)
    return rows


def window_matrix(days: pd.DataFrame, rows: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Ventana de 21 días por fila (lag 0 = hoy) + máscaras + historial. Imputación causal."""
    days = days.sort_values(["player_id", "date"]).reset_index(drop=True)
    values = days[DAILY].astype(float)
    mask = values.isna().astype(float)
    past_median = values.groupby(days["player_id"]).transform(
        lambda s: s.shift(1).expanding().median()
    )
    values = values.fillna(past_median).fillna(0.0)
    blocks, names = [], []
    for lag in range(WINDOW):
        shifted = values.groupby(days["player_id"]).shift(lag)
        shifted_mask = mask.groupby(days["player_id"]).shift(lag).fillna(1.0)
        blocks += [shifted.fillna(0.0).to_numpy(), shifted_mask.to_numpy()]
        names += [f"{c}_lag{lag}" for c in DAILY] + [f"{c}_missing_lag{lag}" for c in DAILY]
    matrix = pd.DataFrame(np.hstack(blocks), columns=names)
    matrix[["player_id", "date"]] = days[["player_id", "date"]].to_numpy()
    merged = rows[["player_id", "date", "past_injury_count", "days_since_last_injury"]].merge(
        matrix, on=["player_id", "date"], how="left"
    )
    merged["days_since_last_injury"] = merged["days_since_last_injury"].fillna(365).clip(upper=365)
    columns = ["past_injury_count", "days_since_last_injury", *names]
    return merged[columns].to_numpy(dtype=np.float32), columns


# --------------------------------------------------------------------- DeepHit
def _net(n_in: int, layers: list[int], dropout: float):
    import torch.nn as nn

    modules, size = [], n_in
    for width in layers:
        modules += [nn.Linear(size, width), nn.ReLU(), nn.BatchNorm1d(width), nn.Dropout(dropout)]
        size = width
    modules.append(nn.Linear(size, HORIZON + 1))  # días 1..7 + "más allá"
    return nn.Sequential(*modules)


def deephit_loss(logits, duration, event, alpha: float, sigma: float = SIGMA):
    """Pérdida DeepHit (riesgo único, tiempo discreto) con censura."""
    import torch

    pmf = torch.softmax(logits, dim=1)  # (n, 8)
    index = (duration - 1).long()  # día del evento/censura -> índice 0..6
    cif = torch.cumsum(pmf, dim=1)  # F(t) acumulada
    eps = 1e-8
    p_event = pmf.gather(1, index.unsqueeze(1)).squeeze(1)
    surv = 1 - cif.gather(1, index.unsqueeze(1)).squeeze(1)  # sigue sin evento tras su tiempo
    nll = -(event * torch.log(p_event + eps) + (1 - event) * torch.log(surv + eps)).mean()
    # Ranking: i con evento antes que j -> F_i(T_i) > F_j(T_i)
    f_at_ti = cif[:, index]  # (n, n): F_j(T_i) en columna i
    diag = f_at_ti.diagonal()
    pairs = (event.unsqueeze(1) == 1) & (duration.unsqueeze(1) < duration.unsqueeze(0))
    diff = diag.unsqueeze(1) - f_at_ti.t()
    rank = (torch.exp(-diff / sigma) * pairs).sum() / pairs.sum().clamp(min=1)
    return alpha * nll + (1 - alpha) * rank


def train_deephit(
    x, duration, event, config: dict, x_valid=None, valid_eval=None, epochs: int = 40
):
    import torch

    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    mean, std = x.mean(axis=0), x.std(axis=0) + 1e-6
    net = _net(x.shape[1], config["layers"], config["dropout"])
    optimizer = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=1e-4)
    xt = torch.tensor((x - mean) / std, dtype=torch.float32)
    dt = torch.tensor(duration, dtype=torch.float32)
    et = torch.tensor(event, dtype=torch.float32)
    best_state, best_score, patience = None, -1.0, 0
    generator = np.random.default_rng(SEED)
    for _ in range(epochs):
        net.train()
        order = generator.permutation(len(xt))
        for start in range(0, len(order), 512):
            batch = order[start : start + 512]
            if len(batch) < 2:
                continue
            optimizer.zero_grad()
            loss = deephit_loss(net(xt[batch]), dt[batch], et[batch], config["alpha"])
            loss.backward()
            optimizer.step()
        if x_valid is not None:
            score = valid_eval(predict_cif(net, x_valid, mean, std))
            if score > best_score + 1e-4:
                best_score, best_state, patience = (
                    score,
                    {k: v.clone() for k, v in net.state_dict().items()},
                    0,
                )
            else:
                patience += 1
                if patience >= 6:
                    break
    if best_state is not None:
        net.load_state_dict(best_state)
    return net, mean, std


def predict_cif(net, x, mean, std) -> np.ndarray:
    import torch

    net.eval()
    with torch.no_grad():
        pmf = torch.softmax(net(torch.tensor((x - mean) / std, dtype=torch.float32)), dim=1)
    return torch.cumsum(pmf, dim=1).numpy()[:, :HORIZON]  # F(1..7)


# --------------------------------------------------------------------- métricas
def c_index(duration: np.ndarray, event: np.ndarray, risk: np.ndarray) -> float:
    """Harrell: pares comparables (i con evento y T_i < T_j); concordante si riesgo_i > riesgo_j."""
    concordant, comparable = 0.0, 0
    events = np.flatnonzero(event == 1)
    for i in events:
        later = duration > duration[i]
        comparable += int(later.sum())
        concordant += float((risk[i] > risk[later]).sum() + 0.5 * (risk[i] == risk[later]).sum())
    return concordant / comparable if comparable else float("nan")


def brier_at_horizon(event: np.ndarray, fully: np.ndarray, cif7: np.ndarray) -> float:
    return float(np.mean((event[fully] - cif7[fully]) ** 2)) if fully.any() else float("nan")


# --------------------------------------------------------------------- experimento
def chronological_folds(rows: pd.DataFrame):
    from src.evaluation.validation import ROLLING_ORIGIN_FOLDS

    for train_end, test_end in ROLLING_ORIGIN_FOLDS:
        te, tt = pd.Timestamp(train_end), pd.Timestamp(test_end)
        train = np.flatnonzero(rows["date"] <= te - pd.Timedelta(days=HORIZON))
        test = np.flatnonzero((rows["date"] > te) & (rows["date"] <= tt))
        yield f"test hasta {test_end}", train, test


def group_folds(rows: pd.DataFrame, k: int = 5):
    players = np.array(sorted(rows["player_id"].unique()))
    rng = np.random.default_rng(SEED)
    rng.shuffle(players)
    for index, chunk in enumerate(np.array_split(players, k)):
        test = np.flatnonzero(rows["player_id"].isin(chunk))
        train = np.flatnonzero(~rows["player_id"].isin(chunk))
        yield f"grupo {index + 1}", train, test


def evaluate_fold(x, rows, train, test, config) -> dict:
    """Entrena con early stopping en el último 20 % (cronológico) del train y evalúa en test."""
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    tr = rows.iloc[train]
    cut = tr["date"].quantile(0.8)
    inner, valid = train[tr["date"].to_numpy() <= cut], train[tr["date"].to_numpy() > cut]
    dur, ev = rows["duration"].to_numpy(), rows["event"].to_numpy()

    def valid_eval(cif):
        return c_index(dur[valid], ev[valid], cif[:, -1])

    net, mean, std = train_deephit(x[inner], dur[inner], ev[inner], config, x[valid], valid_eval)
    cif = predict_cif(net, x[test], mean, std)
    fully = rows["fully_followed"].to_numpy()[test]
    days_since = rows["days_since_last_injury"].to_numpy()[test]
    recent = np.where(np.isnan(days_since), 0.0, 1.0 / (1.0 + days_since))
    # Regresión logística sobre la misma entrada (riesgo = probabilidad de evento en 7 días).
    lr = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000),
    )
    lr.fit(x[train], ev[train])
    lr_risk = lr.predict_proba(x[test])[:, 1]
    prevalence = np.full(len(test), ev[train].mean())
    return {
        "test_rows": int(len(test)),
        "test_events": int(ev[test].sum()),
        "censored": int(((ev[test] == 0) & (dur[test] < HORIZON)).sum()),
        "c_index": {
            "deephit": c_index(dur[test], ev[test], cif[:, -1]),
            "baseline_lesion_reciente": c_index(dur[test], ev[test], recent),
            "regresion_logistica_misma_entrada": c_index(dur[test], ev[test], lr_risk),
        },
        "brier_7d": {
            "deephit": brier_at_horizon(ev[test], fully, cif[:, -1]),
            "prevalencia": brier_at_horizon(ev[test], fully, prevalence),
        },
    }


def summarize(folds: dict) -> dict:
    keys = ["deephit", "baseline_lesion_reciente", "regresion_logistica_misma_entrada"]
    valid = [f for f in folds.values() if f["test_events"] > 0]
    return {
        "c_index_mean": {
            k: round(float(np.nanmean([f["c_index"][k] for f in valid])), 3) for k in keys
        },
        "brier_7d_mean": {
            k: round(float(np.nanmean([f["brier_7d"][k] for f in valid])), 4)
            for k in ("deephit", "prevalencia")
        },
    }


def main() -> None:
    days = real_only(pd.read_parquet(DATA_DIR / "gold" / "player_days.parquet"))
    features = real_only(pd.read_parquet(DATA_DIR / "monitoring" / "player_features.parquet"))
    episodes = real_only(pd.read_parquet(DATA_DIR / "gold" / "injury_episodes.parquet"))
    rows = survival_table(days, features, episodes).reset_index(drop=True)
    x, columns = window_matrix(days, rows)
    dataset = {
        "rows": int(len(rows)),
        "events": int(rows["event"].sum()),
        "censored_before_7": int(((rows["event"] == 0) & (rows["duration"] < HORIZON)).sum()),
        "inputs": len(columns),
        "window_days": WINDOW,
        "players_with_events": int(rows.loc[rows["event"] == 1, "player_id"].nunique()),
    }
    print(dataset, flush=True)

    chrono = {name: {} for name in CONFIGS}
    for name, config in CONFIGS.items():
        for fold, train, test in chronological_folds(rows):
            chrono[name][fold] = evaluate_fold(x, rows, train, test, config)
        print(name, summarize(chrono[name]), flush=True)
    # Selección de configuración: la de mejor C-index en el PRIMER fold (no se usa el resto).
    first = next(iter(next(iter(chrono.values()))))
    selected = max(CONFIGS, key=lambda n: chrono[n][first]["c_index"]["deephit"])
    groups = {
        fold: evaluate_fold(x, rows, train, test, CONFIGS[selected])
        for fold, train, test in group_folds(rows)
    }
    print("grupos", summarize(groups), flush=True)

    summary = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": dataset,
        "configs": CONFIGS,
        "chronological": {
            name: {"folds": folds, **summarize(folds)} for name, folds in chrono.items()
        },
        "selected_config": selected,
        "selection_rule": (
            f"mejor C-index en el primer periodo ({first}); los otros dos no se usan para "
            "elegir (el primero queda algo optimista para la configuración elegida)"
        ),
        "player_groups_5fold": {"folds": groups, **summarize(groups)},
        "paper_reference_c_index": 0.762,
        "note": "El C-index no es comparable con PR-AUC. El artículo usó lesiones no públicas.",
    }
    (RESULTS / "survival_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
