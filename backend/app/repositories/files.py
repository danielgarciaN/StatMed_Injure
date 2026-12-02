"""Repositorio sobre la salida local del pipeline (carpeta ``data/``).

Mismo contrato que el de Postgres. Sirve para ejecutar la API sin credenciales
(``DATA_SOURCE=files`` tras ``python -m pipeline.run --sample``) y para los tests de
contrato. Solo lee datos generados por el pipeline a partir de SoccerMon.
"""

import json
import logging
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from app.repositories.base import Row
from app.repositories.postgres import MIN_REPORTS_FOR_DEFAULT_DATE

logger = logging.getLogger(__name__)

ACTION_COLUMNS = [
    "action_id",
    "alert_id",
    "player_id",
    "status",
    "action",
    "note",
    "author",
    "created_at",
]


def _rows(frame: pd.DataFrame) -> list[Row]:
    frame = frame.copy()
    for column in frame.columns:
        if pd.api.types.is_datetime64_any_dtype(frame[column]):
            frame[column] = frame[column].dt.date
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


class FilesRepository:
    def __init__(self, data_dir: Path, model_summary: Path | None = None, actions=None):
        # ``actions``: repositorio (p. ej. Postgres) donde guardar la gestión de alertas. Sin
        # él se usa un CSV local (válido en desarrollo, no en un despliegue sin disco).
        self._action_store = actions
        gold, monitoring = data_dir / "gold", data_dir / "monitoring"
        self._players = pd.read_parquet(gold / "players.parquet")
        days = pd.read_parquet(gold / "player_days.parquet")
        features = pd.read_parquet(monitoring / "player_features.parquet")
        self._daily = days.merge(features.drop(columns=["team_id"]), on=["player_id", "date"])
        self._alerts = pd.read_parquet(monitoring / "alerts.parquet")
        self._signals = pd.read_parquet(monitoring / "signals.parquet")
        self._signals.insert(0, "id", range(1, len(self._signals) + 1))
        self._episodes = pd.read_parquet(gold / "injury_episodes.parquet").merge(
            self._players[["player_id", "team_id"]], on="player_id"
        )
        self._sessions = pd.read_parquet(gold / "player_sessions.parquet")
        self._dictionary = pd.read_csv(gold / "data_dictionary.csv")
        outputs = data_dir / "models" / "model_outputs.parquet"
        self._outputs = pd.read_parquet(outputs) if outputs.exists() else pd.DataFrame()
        # Configuración del staff (opcional, fuera de Git). Sin fichero: todo por defecto.
        profiles = data_dir / "reference" / "monitoring_profiles.json"
        self._profiles = (
            json.loads(profiles.read_text(encoding="utf-8")) if profiles.exists() else {}
        )
        reviews = data_dir / "reference" / "alert_reviews.csv"
        self._reviews = pd.read_csv(reviews) if reviews.exists() else pd.DataFrame()
        # Actuaciones del staff en local (en producción: tabla alert_actions de Supabase).
        self._actions_path = data_dir / "reference" / "alert_actions.csv"
        self._run = json.loads((data_dir / "pipeline_run.json").read_text(encoding="utf-8"))
        self._model = (
            json.loads(model_summary.read_text(encoding="utf-8"))
            if model_summary and model_summary.exists()
            else None
        )

    @staticmethod
    def _filter(
        frame: pd.DataFrame,
        date_from: date | None = None,
        date_to: date | None = None,
        team_id: str | None = None,
        player_id: str | None = None,
    ) -> pd.DataFrame:
        mask = pd.Series(True, index=frame.index)
        if date_from is not None:
            mask &= frame["date"] >= pd.Timestamp(date_from)
        if date_to is not None:
            mask &= frame["date"] <= pd.Timestamp(date_to)
        if team_id is not None:
            mask &= frame["team_id"] == team_id
        if player_id is not None:
            mask &= frame["player_id"] == player_id
        return frame[mask]

    def teams(self) -> list[Row]:
        teams = (
            self._players.groupby(["team_id", "team_name"])
            .agg(
                players=("player_id", "size"),
                first_date=("first_date", "min"),
                last_date=("last_date", "max"),
            )
            .reset_index()
            .rename(columns={"team_name": "name"})
        )
        return _rows(teams)

    def players(self, team_id: str | None = None) -> list[Row]:
        frame = (
            self._players if team_id is None else self._players[self._players["team_id"] == team_id]
        )
        return _rows(frame.sort_values("player_code"))

    def player(self, player_id: str) -> Row | None:
        rows = _rows(self._players[self._players["player_id"] == player_id])
        return rows[0] if rows else None

    def default_date(self, team_id: str) -> date | None:
        team = self._daily[self._daily["team_id"] == team_id]
        # La fecha por defecto la marcan los datos reales, no los perfiles de validación.
        if "is_synthetic" in self._players:
            flagged = self._players["is_synthetic"].fillna(False).astype(bool)
            team = team[~team["player_id"].isin(self._players.loc[flagged, "player_id"])]
        reports = team.groupby("date")["wellness_reported"].sum()
        enough = reports[reports >= MIN_REPORTS_FOR_DEFAULT_DATE]
        return enough.index.max().date() if len(enough) else None

    def daily(self, date_from, date_to, team_id=None, player_id=None) -> list[Row]:
        frame = self._filter(self._daily, date_from, date_to, team_id, player_id)
        return _rows(frame.sort_values(["player_id", "date"]))

    def alerts(self, date_from, date_to, team_id=None, player_id=None) -> list[Row]:
        frame = self._filter(self._alerts, date_from, date_to, team_id, player_id)
        return _rows(frame.sort_values(["date", "player_id"], ascending=[False, True]))

    def signals(self, date_from, date_to, team_id=None, player_id=None) -> list[Row]:
        frame = self._filter(self._signals, date_from, date_to, team_id, player_id)
        return _rows(frame.sort_values(["date", "player_id"], ascending=[False, True]))

    def episodes(self, team_id: str | None = None, player_id: str | None = None) -> list[Row]:
        frame = self._episodes
        if team_id is not None:
            frame = frame[frame["team_id"] == team_id]
        if player_id is not None:
            frame = frame[frame["player_id"] == player_id]
        return _rows(frame.sort_values("start_date", ascending=False))

    def sessions(self, player_id: str, date_from: date, date_to: date) -> list[Row]:
        frame = self._filter(self._sessions, date_from, date_to, None, player_id)
        return _rows(frame.sort_values(["date", "session_number"]))

    def alert_reviews(self, alert_ids: list[str]) -> dict[str, Row]:
        if self._reviews.empty:
            return {}
        rows = _rows(self._reviews[self._reviews["alert_id"].isin(alert_ids)])
        return {row["alert_id"]: row for row in rows}

    def _actions(self) -> pd.DataFrame:
        if not self._actions_path.exists():
            return pd.DataFrame(columns=ACTION_COLUMNS)
        return pd.read_csv(self._actions_path, dtype=str, keep_default_na=False)

    def alert_actions(self, alert_ids: list[str]) -> dict[str, list[Row]]:
        if self._action_store is not None:
            try:
                return self._action_store.alert_actions(alert_ids)
            except Exception:  # p. ej. Supabase pausado: el resto de la app sigue funcionando
                logger.warning("Gestión de alertas no disponible (lectura)", exc_info=True)
                return {}
        frame = self._actions()
        frame = frame[frame["alert_id"].isin(alert_ids)].sort_values("created_at")
        result: dict[str, list[Row]] = {}
        for row in frame.to_dict("records"):
            row = {k: (v if v != "" else None) for k, v in row.items()}
            row["created_at"] = datetime.fromisoformat(row["created_at"])
            result.setdefault(row["alert_id"], []).append(row)
        return result

    def add_alert_action(self, row: Row) -> Row:
        if self._action_store is not None:
            return self._action_store.add_alert_action(row)
        stored = {
            **row,
            "action_id": str(uuid.uuid4()),
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        frame = pd.concat([self._actions(), pd.DataFrame([stored])], ignore_index=True)
        self._actions_path.parent.mkdir(parents=True, exist_ok=True)
        frame[ACTION_COLUMNS].to_csv(self._actions_path, index=False)
        return {**stored, "created_at": datetime.fromisoformat(stored["created_at"])}

    def monitoring_profile(self, player_id: str) -> Row | None:
        player = self.player(player_id)
        if player is None:
            return None
        found = self._profiles.get(player_id) or self._profiles.get(player["player_code"])
        return {"player_id": player_id, **found} if found else None

    def _outputs_of(self, model_type: str) -> pd.DataFrame:
        if self._outputs.empty or "model_type" not in self._outputs:
            return pd.DataFrame()
        return self._outputs[self._outputs["model_type"] == model_type]

    def team_model_outputs(self, team_id: str, day: date, model_type: str = "injury") -> list[Row]:
        outputs = self._outputs_of(model_type)
        if outputs.empty:
            return []
        team = set(self._players.loc[self._players["team_id"] == team_id, "player_id"])
        frame = outputs[(outputs["date"] == pd.Timestamp(day)) & outputs["player_id"].isin(team)]
        return _rows(frame)

    def model_outputs(self, player_id, date_from, date_to, model_type="injury") -> list[Row]:
        outputs = self._outputs_of(model_type)
        if outputs.empty:
            return []
        frame = self._filter(outputs, date_from, date_to, None, player_id)
        return _rows(frame.sort_values("date"))

    def pipeline_run(self) -> Row | None:
        return self._run

    def model_run(self) -> Row | None:
        return self._model

    def data_dictionary(self) -> list[Row]:
        frame = self._dictionary.rename(columns={"column": "column_name"})
        frame.insert(0, "table_name", "player_days")
        return _rows(frame)
