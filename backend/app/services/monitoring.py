"""Lógica de producto: convierte filas del repositorio en las respuestas de la API.

No calcula estadística nueva: las métricas derivadas, señales y alertas ya vienen del
pipeline. Aquí solo se decide QUÉ enseñar para una fecha: estado de cada jugador,
lecturas "actual vs habitual", listas ordenadas y línea temporal.

Dos sistemas separados, también en la API:
  - Monitorización estadística (señales y alertas): compara al jugador consigo mismo.
  - Modelo de ML (predicción): solo si un modelo aprobado ha escrito ``model_outputs``.
"""

import json
from collections import defaultdict
from datetime import date, timedelta
from statistics import fmean

from app import schemas
from app.repositories.base import Repository, Row
from app.services import language, predictions_page, vocabulary
from app.services.summary import SummaryContext, build_summary

LEVEL_RANK = {"priority": 2, "attention": 1}
GATE_WORDS = {"approved": "aprobado", "experimental": "experimental", "rejected": "rechazado"}
ATTENTION_ORDER = {"priority": 0, "attention": 1, "no_data": 2, "normal": 3}
# Igual que LOAD_MIN_KNOWN_7D del pipeline: días con carga conocida para comparar.
LOAD_COMPARABLE_DAYS = 6
TEAM_MIN_CHANGE = 0.2


class NotFound(Exception):
    """Equipo, jugador o alerta inexistente."""


LEVEL_PRIORITY = {"elevated": 0, "moderate": 1, "low": 2, "insufficient_data": 3}


def ranking_key(row) -> tuple:
    """Prioridad predictiva: nivel (Atención primero), percentil descendente, código."""
    percentile = row.percentile if row.percentile is not None else -1
    return (LEVEL_PRIORITY.get(row.level, 9), -percentile, row.player_code)


def _outcome(value) -> bool | None:
    """observed_outcome puede llegar como bool, None o NaN (parquet)."""
    if value is None or value != value:  # NaN
        return None
    return bool(value)


def _mean(values: list[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    return fmean(present) if present else None


class MonitoringService:
    def __init__(self, repository: Repository):
        self.repository = repository
        run = repository.pipeline_run() or {}
        catalog = run.get("catalog", {})
        self.run = run
        self.rules: dict = catalog.get("rules", {})
        self.metrics: dict = catalog.get("metrics", {})
        self.body_areas: dict = catalog.get("body_areas", {})
        self.severities: dict = catalog.get("severities", {})
        self.symptoms: dict = catalog.get("symptoms", {})
        self.categories: dict = catalog.get("categories", {})
        self.statuses: dict = catalog.get("alert_statuses", {})
        self.default_profile: dict = catalog.get("default_monitoring_profile", {})
        self.organization: dict = catalog.get("organization", {})
        self.model_status: dict = catalog.get("model_status", {})
        self.active_days: int = self.rules.get("alert_active_days", 3)
        self.no_data_days: int = self.rules.get("no_data_days", 7)
        self.range_k: float = self.rules.get("range_k", 1.0)
        self._teams: list[schemas.Team] | None = None

    # ------------------------------------------------------------------ equipos
    def teams(self) -> list[schemas.Team]:
        # Los datos solo cambian cuando se vuelve a cargar el pipeline: se memoriza.
        if self._teams is None:
            mode = self.run.get("dataset_mode", "real")
            demo_date = (self.run.get("demo") or {}).get("demo_date")
            self._teams = []
            for team in self.repository.teams():
                default = self.repository.default_date(team["team_id"]) or team["last_date"]
                # Modo validación: se abre en el día preparado para la prueba.
                if mode == "demo" and demo_date:
                    default = date.fromisoformat(demo_date)
                self._teams.append(
                    schemas.Team(
                        **team,
                        organization=self.organization.get("name"),
                        default_date=default,
                        dataset_mode=mode,
                    )
                )
        return self._teams

    def team(self, team_id: str) -> schemas.Team:
        for team in self.teams():
            if team.team_id == team_id:
                return team
        raise NotFound(team_id)

    def _resolve_date(self, team: schemas.Team, day: date | None) -> date:
        if day is None:
            return team.default_date
        return min(max(day, team.first_date), team.last_date)

    # --------------------------------------------------------------- identidad
    @staticmethod
    def _identity(player: Row) -> dict:
        """Nombre, foto y posición del jugador (None si la fuente no los tiene)."""
        position = player.get("position")
        return {
            "player_name": vocabulary.player_name(
                player["player_code"], player.get("display_name")
            ),
            "photo_url": player.get("photo_url"),
            "position_label": vocabulary.POSITION_LABELS.get(position) if position else None,
        }

    @staticmethod
    def _questionnaire(row: Row | None) -> schemas.Questionnaire | None:
        if not row or row.get("questionnaire_expected_7d") is None:
            return None
        return schemas.Questionnaire(
            completed=int(row.get("questionnaire_completed_7d") or 0),
            expected=int(row["questionnaire_expected_7d"]),
        )

    # ------------------------------------------------------------- vocabulario
    def _areas(self, text: str | None) -> list[str]:
        if not text:
            return []
        return [self.body_areas.get(area, area.replace("_", " ")) for area in text.split(";")]

    def _metric_info(self, metric: str) -> dict:
        return self.metrics.get(metric, {"label": metric, "scale": "", "higher_is_better": True})

    # ------------------------------------------------------------------ lecturas
    def _reading(self, metric: str, rows: list[Row], day: date) -> schemas.MetricReading:
        """Lectura "actual vs habitual" con el último valor de los días vigentes."""
        info = self._metric_info(metric)
        recent_key = "atl_7d" if metric == "load_7d_sum" else f"{metric}_7d_mean"
        prefix = "load_7d" if metric == "load_7d_sum" else metric
        window_start = day - timedelta(days=self.active_days - 1)
        current = next(
            (
                row
                for row in reversed(rows)
                if window_start <= row["date"] <= day and row.get(metric) is not None
            ),
            None,
        )
        base = {
            "metric": metric,
            "label": info["label"],
            "scale": info["scale"],
            "description": info.get("description", ""),
            "higher_is_better": info.get("higher_is_better", True),
        }
        if current is None:
            return schemas.MetricReading(
                **base,
                value=None,
                value_date=None,
                usual=None,
                usual_low=None,
                usual_high=None,
                delta=None,
                recent_mean=None,
                trend=None,
                status="no_data",
                state_label=language.state_label(info, None, "no_data"),
            )
        value, usual = current[metric], current.get(f"{prefix}_usual")
        spread = current.get(f"{prefix}_usual_std")
        recent = None if metric == "load_7d_sum" else current.get(recent_key)
        known = current.get("load_7d_known_days")
        # Carga con menos de 6 días conocidos: se enseña, pero no se compara.
        incomplete = metric == "load_7d_sum" and (known is None or known < LOAD_COMPARABLE_DAYS)
        if usual is None or spread is None or incomplete:
            return schemas.MetricReading(
                **base,
                value=value,
                value_date=current["date"],
                usual=None,
                usual_low=None,
                usual_high=None,
                delta=None,
                recent_mean=recent,
                trend=None,
                status="no_reference",
                state_label=(
                    f"Sin comparación: {int(known or 0)} de 7 días con dato de carga"
                    if incomplete
                    else language.state_label(info, None, "no_reference")
                ),
            )
        low, high = usual - self.range_k * spread, usual + self.range_k * spread
        if info.get("min") is not None:
            low = max(low, info["min"])
        if info.get("max") is not None:
            high = min(high, info["max"])
        status = "below" if value < low else "above" if value > high else "within"
        trend = None
        reference = value if metric == "load_7d_sum" else recent
        if reference is not None:
            change = reference - usual
            trend = "up" if change > spread / 2 else "down" if change < -spread / 2 else "stable"
        raw_change = value - usual
        direction = language.interpret(info, raw_change, status != "within")
        return schemas.MetricReading(
            **base,
            value=value,
            value_date=current["date"],
            usual=usual,
            usual_low=low,
            usual_high=high,
            delta=raw_change,
            recent_mean=recent,
            trend=trend,
            status=status,
            raw_change=raw_change,
            health_direction=direction,
            state_label=language.state_label(info, direction, status),
            change_label=language.change_label(info, raw_change, direction),
            tone=language.tone(direction, status),
        )

    # -------------------------------------------------------------------- alertas
    def _alerts(
        self, alerts: list[Row], signals: list[Row], players: dict[str, Row]
    ) -> list[schemas.Alert]:
        by_key: dict[tuple, list[Row]] = defaultdict(list)
        for signal in signals:
            by_key[(signal["player_id"], signal["date"])].append(signal)
        ids = [alert["alert_id"] for alert in alerts]
        reviews = self.repository.alert_reviews(ids)
        actions = self.repository.alert_actions(ids)
        result = []
        for alert in alerts:
            items = sorted(
                by_key.get((alert["player_id"], alert["date"]), []),
                key=lambda item: -LEVEL_RANK[item["level"]],
            )
            player = players[alert["player_id"]]
            categories = [item for item in (alert.get("categories") or "").split(";") if item]
            history = [self._action(row) for row in actions.get(alert["alert_id"], [])]
            # Estado = última actuación del staff. Sin actuaciones: revisión antigua o pendiente.
            legacy = (reviews.get(alert["alert_id"]) or {}).get("status", "pending")
            legacy = {"reviewed": "resolved"}.get(legacy, legacy)
            status = history[-1].status if history else legacy
            result.append(
                schemas.Alert(
                    alert_id=alert["alert_id"],
                    player_id=alert["player_id"],
                    player_code=player["player_code"],
                    **self._identity(player),
                    date=alert["date"],
                    level=alert["level"],
                    categories=categories,
                    category_labels=[self.categories.get(item, item) for item in categories],
                    status=status,
                    status_label=self.statuses.get(status, status),
                    title=alert["title"],
                    context=alert["context"],
                    n_signals=alert["n_signals"],
                    rules_version=alert["rules_version"],
                    actions=history,
                    signals=[
                        schemas.Signal(
                            signal_type=item["signal_type"],
                            metric=item["metric"],
                            label=self._signal_label(item),
                            level=item["level"],
                            value=item["value"],
                            usual=item["usual"],
                            usual_low=item["usual_low"],
                            usual_high=item["usual_high"],
                            delta=item["delta"],
                            streak=item["streak"],
                            since_date=item["since_date"],
                            explanation=item["explanation"],
                            category=item["category"],
                            category_label=self.categories.get(item["category"], ""),
                            direction=item.get("direction"),
                            state_label=self._signal_state(item),
                        )
                        for item in items
                    ],
                )
            )
        return result

    def _signal_label(self, signal: Row) -> str:
        if signal["signal_type"] == "complaint_reported":
            return "Molestia reportada"
        if signal["signal_type"] == "illness_reported":
            return "Síntomas de enfermedad"
        if signal["signal_type"] == "recent_complaint":
            return "Molestia reciente"
        if signal["signal_type"] == "readiness_low":
            return "Disposición baja"
        return self._metric_info(signal["metric"])["label"]

    def _signal_state(self, signal: Row) -> str | None:
        """Estado real que describe la señal ("Más dolor muscular de lo habitual")."""
        if signal["signal_type"] == "wellness_below_usual":
            return language.state_label(self._metric_info(signal["metric"]), "worsening", "below")
        if signal["signal_type"] == "load_above_usual":
            return language.state_label(self._metric_info(signal["metric"]), "higher", "above")
        return None

    # --------------------------------------------------------------- estado diario
    def _condition(self, today: Row | None, recent: list[Row]) -> schemas.Condition:
        if today and today["in_injury_episode"]:
            episode_rows = [
                row
                for row in recent
                if row["injury_episode_id"] == today["injury_episode_id"]
                and row["injury_max_severity"]
            ]
            major = any(row["injury_max_severity"] == "major" for row in episode_rows)
            return "complaint_major" if major else "complaint_minor"
        if any(row["illness_reported"] for row in recent[-self.active_days :]):
            return "illness"
        return "no_issues"

    def _summaries(
        self, team: schemas.Team, day: date
    ) -> tuple[list[schemas.PlayerSummary], list[Row], list[Row], dict[str, Row]]:
        """Estado de cada jugador de la plantilla en ``day`` (y filas usadas)."""
        window_start = day - timedelta(days=27)
        players = [
            player
            for player in self.repository.players(team.team_id)
            if player["first_date"] <= day <= player["last_date"]
        ]
        roster = {player["player_id"]: player for player in self.repository.players(team.team_id)}
        daily = self.repository.daily(window_start, day, team_id=team.team_id)
        alerts = self.repository.alerts(window_start, day, team_id=team.team_id)
        episodes = {
            episode["episode_id"]: episode
            for episode in self.repository.episodes(team_id=team.team_id)
        }
        rows_by_player: dict[str, list[Row]] = defaultdict(list)
        for row in daily:
            rows_by_player[row["player_id"]].append(row)
        active_from = day - timedelta(days=self.active_days - 1)
        active_alerts: dict[str, list[Row]] = defaultdict(list)
        for alert in alerts:
            if alert["date"] >= active_from:
                active_alerts[alert["player_id"]].append(alert)

        summaries = []
        for player in players:
            rows = rows_by_player.get(player["player_id"], [])
            today = rows[-1] if rows and rows[-1]["date"] == day else None
            last_week = [
                row for row in rows if row["date"] > day - timedelta(days=self.no_data_days)
            ]
            has_activity = any(
                row["has_session"] or row["wellness_reported"] or row.get("has_gps")
                for row in last_week
            )
            player_alerts = active_alerts.get(player["player_id"], [])
            if player_alerts:
                top = max(
                    player_alerts, key=lambda alert: (LEVEL_RANK[alert["level"]], alert["date"])
                )
                attention, title = top["level"], top["title"]
                alert_categories = [
                    self.categories.get(item, item)
                    for item in (top.get("categories") or "").split(";")
                    if item
                ]
            else:
                attention, title = ("normal" if has_activity else "no_data"), None
                alert_categories = []
            condition = self._condition(today, rows)
            episode = episodes.get(today["injury_episode_id"]) if today else None
            reported = [row["date"] for row in rows if row["wellness_reported"]]
            readings = {
                metric: self._reading(metric, rows, day)
                for metric in ("fatigue", "readiness", "soreness", "sleep_quality")
            }
            score_items = [
                self._reading(metric, rows, day) for metric in vocabulary.WELLNESS_SCORE_ITEMS
            ]
            summaries.append(
                schemas.PlayerSummary(
                    player_id=player["player_id"],
                    player_code=player["player_code"],
                    **self._identity(player),
                    position=player.get("position"),
                    attention_level=attention,
                    condition=condition,
                    condition_label=vocabulary.CONDITION_LABELS[condition],
                    complaint_areas=self._areas(episode["body_areas"]) if episode else [],
                    complaint_since=episode["start_date"] if episode else None,
                    load=self._reading("load_7d_sum", rows, day),
                    **readings,
                    wellness_score=_mean([item.value for item in score_items]),
                    wellness_score_usual=_mean([item.usual for item in score_items]),
                    active_alerts=len(player_alerts),
                    alert_title=title,
                    alert_categories=alert_categories,
                    last_report_date=max(reported) if reported else None,
                    questionnaire=self._questionnaire(today),
                )
            )
        summaries.sort(
            key=lambda item: (
                ATTENTION_ORDER[item.attention_level],
                -item.active_alerts,
                item.player_code,
            )
        )
        return summaries, daily, alerts, roster

    def _window(self) -> schemas.Window:
        return schemas.Window(
            alert_active_days=self.active_days,
            no_data_days=self.no_data_days,
            reference_window_days=self.rules.get("reference_window_days", 28),
        )

    # ------------------------------------------------------------------ dashboard
    def _team_metric(
        self, metric: str, today: list[Row], previous_week: list[Row]
    ) -> schemas.TeamMetric:
        """Media del equipo hoy frente a la media de los 7 días anteriores.

        ``wellness_index`` = media de los ítems 1-5 (fatiga, ánimo, sueño, dolor, estrés)
        de cada jugador que respondió, y luego media del equipo.
        """

        def value(row: Row) -> float | None:
            if metric != "wellness_index":
                return row.get(metric)
            return _mean([row.get(item) for item in vocabulary.WELLNESS_SCORE_ITEMS])

        today_values = [value(row) for row in today if value(row) is not None]
        week_values = [value(row) for row in previous_week if value(row) is not None]
        mean_today, mean_week = _mean(today_values), _mean(week_values)
        info = (
            {
                "label": "Bienestar medio",
                "scale": "1-5 (5 = mejor)",
                "higher_is_better": True,
                "unit": "",
            }
            if metric == "wellness_index"
            else self._metric_info(metric)
        )
        delta = mean_today - mean_week if mean_today is not None and mean_week is not None else None
        # Equipo: un cambio de media de 0,2 puntos (o 0,2 h) ya es relevante.
        team_info = {**info, "minimal_change": TEAM_MIN_CHANGE}
        direction = language.interpret(team_info, delta, outside_range=True)
        return schemas.TeamMetric(
            metric=metric,
            label=info["label"],
            scale=info["scale"],
            team_mean=mean_today,
            team_mean_7d=mean_week,
            delta=delta,
            n_reported=len(today_values),
            tone=language.tone(direction, "within" if delta is not None else "no_data"),
            change_label=language.change_label(team_info, delta, direction),
        )

    def _model_snapshot(
        self, team_id: str, day: date, model_type: str = "injury"
    ) -> schemas.ModelSnapshot:
        """Resumen de un modelo. Solo con modelo aprobado y salidas reales en esa fecha."""
        empty = schemas.ModelSnapshot(available=False, model_type=model_type)
        if not self._status(model_type).get("available"):
            return empty
        outputs = self.repository.team_model_outputs(team_id, day, model_type)
        if not outputs:
            return empty
        levels = [row["level"] for row in outputs]
        return schemas.ModelSnapshot(
            available=True,
            model_type=model_type,
            title=vocabulary.MODEL_TITLES[model_type],
            insufficient_data=levels.count("insufficient_data"),
            horizon_days=outputs[0]["horizon_days"],
            model_version=outputs[0]["model_version"],
            players_scored=len(outputs),
            elevated=levels.count("elevated"),
            moderate=levels.count("moderate"),
            low=levels.count("low"),
        )

    def dashboard(self, team_id: str, day: date | None) -> schemas.Dashboard:
        team = self.team(team_id)
        day = self._resolve_date(team, day)
        summaries, daily, alerts, roster = self._summaries(team, day)
        today_rows = [row for row in daily if row["date"] == day]
        counts = schemas.DashboardCounts(
            squad=len(summaries),
            normal=sum(item.attention_level == "normal" for item in summaries),
            attention=sum(item.attention_level == "attention" for item in summaries),
            priority=sum(item.attention_level == "priority" for item in summaries),
            no_data=sum(item.attention_level == "no_data" for item in summaries),
            with_complaint=sum(item.condition.startswith("complaint") for item in summaries),
            reported_today=sum(row["wellness_reported"] for row in today_rows),
        )
        previous_week = [row for row in daily if day - timedelta(days=7) <= row["date"] < day]
        wellness = [
            self._team_metric(metric, today_rows, previous_week)
            for metric in vocabulary.WELLNESS_METRICS
        ]
        wellness_index = self._team_metric("wellness_index", today_rows, previous_week)
        by_date: dict[date, list[Row]] = defaultdict(list)
        for row in daily:
            by_date[row["date"]].append(row)
        alerts_by_date: dict[date, int] = defaultdict(int)
        for alert in alerts:
            alerts_by_date[alert["date"]] += 1
        trend = [
            schemas.TeamTrendPoint(
                date=current,
                load_mean=_mean([row["daily_load"] for row in rows]),
                readiness_mean=_mean([row["readiness"] for row in rows]),
                fatigue_mean=_mean([row["fatigue"] for row in rows]),
                reported_share=sum(row["wellness_reported"] for row in rows) / len(rows),
                alerts=alerts_by_date.get(current, 0),
                match_day=any(row["team_match_day"] for row in rows),
            )
            for current, rows in sorted(by_date.items())
        ]
        active_from = day - timedelta(days=self.active_days - 1)
        recent = [alert for alert in alerts if alert["date"] >= active_from]
        signals = self.repository.signals(active_from, day, team_id=team.team_id)
        return schemas.Dashboard(
            team=team,
            date=day,
            window=self._window(),
            wellness_index=wellness_index,
            model=self._model_snapshot(team.team_id, day, "injury"),
            recovery=self._model_snapshot(team.team_id, day, "recovery"),
            readiness=self._model_snapshot(team.team_id, day, "readiness"),
            model_highlights=self._model_highlights(team.team_id, day),
            counts=counts,
            attention_players=[
                item for item in summaries if item.attention_level in ("priority", "attention")
            ],
            recent_alerts=self._alerts(recent, signals, roster),
            wellness=wellness,
            trend=trend,
        )

    def squad(self, team_id: str, day: date | None) -> schemas.Squad:
        team = self.team(team_id)
        day = self._resolve_date(team, day)
        summaries, *_ = self._summaries(team, day)
        return schemas.Squad(team=team, date=day, players=summaries)

    def alerts(
        self, team_id: str, day: date | None, days: int, level: str | None
    ) -> schemas.AlertList:
        team = self.team(team_id)
        day = self._resolve_date(team, day)
        start = day - timedelta(days=days - 1)
        alerts = self.repository.alerts(start, day, team_id=team.team_id)
        if level:
            alerts = [alert for alert in alerts if alert["level"] == level]
        signals = self.repository.signals(start, day, team_id=team.team_id)
        roster = {player["player_id"]: player for player in self.repository.players(team.team_id)}
        ordered = sorted(
            self._alerts(alerts, signals, roster),
            key=lambda alert: (alert.date, LEVEL_RANK[alert.level], alert.n_signals),
            reverse=True,
        )
        return schemas.AlertList(team=team, date=day, days=days, alerts=ordered)

    def _action(self, row: Row) -> schemas.AlertAction:
        return schemas.AlertAction(
            action_id=row["action_id"],
            alert_id=row["alert_id"],
            status=row["status"],
            status_label=self.statuses.get(row["status"], row["status"]),
            action=row.get("action"),
            note=row.get("note"),
            author=row["author"],
            created_at=row["created_at"],
        )

    def add_alert_action(self, alert_id: str, payload: schemas.AlertActionIn) -> schemas.Alert:
        """Registra una actuación MANUAL del staff y devuelve la alerta actualizada."""
        alert = self.alert(alert_id)  # NotFound si no existe
        self.repository.add_alert_action(
            {
                "alert_id": alert_id,
                "player_id": alert.player_id,
                "status": payload.status,
                "action": (payload.action or "").strip() or None,
                "note": (payload.note or "").strip() or None,
                "author": payload.author.strip(),
            }
        )
        return self.alert(alert_id)

    def alert(self, alert_id: str) -> schemas.Alert:
        """Detalle de una alerta (id = <código jugador>-<AAAAMMDD>)."""
        code, _, stamp = alert_id.rpartition("-")
        player = next(
            (row for row in self.repository.players() if row["player_code"] == code), None
        )
        if player is None or len(stamp) != 8 or not stamp.isdigit():
            raise NotFound(alert_id)
        day = date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:]))
        rows = self.repository.alerts(day, day, player_id=player["player_id"])
        if not rows:
            raise NotFound(alert_id)
        signals = self.repository.signals(day, day, player_id=player["player_id"])
        return self._alerts(rows, signals, {player["player_id"]: player})[0]

    # -------------------------------------------------------------------- jugador
    def _monitoring_profile(self, player_id: str) -> schemas.MonitoringProfile:
        stored = self.repository.monitoring_profile(player_id)
        profile = {**self.default_profile, **(stored or {})}
        return schemas.MonitoringProfile(
            source="staff" if stored else "default",
            priority_metrics=[
                schemas.MetricRef(metric=metric, label=self._metric_info(metric)["label"])
                for metric in profile.get("priority_metrics", [])
            ],
            reference_window_days=profile.get("reference_window_days", 28),
            custom_limits=profile.get("custom_limits") or {},
            tests=list(profile.get("tests") or []),
            rtp_phase=profile.get("rtp_phase"),
        )

    @staticmethod
    def _gps_summary(rows: list[Row]) -> schemas.GpsSummary | None:
        """Carga externa reciente. None si el jugador no tiene cobertura GPS."""
        latest = rows[-1] if rows else {}
        if latest.get("distance_7d_sum") is None:
            return None
        sessions = [row for row in rows if row.get("has_gps")]
        last = sessions[-1] if sessions else {}
        return schemas.GpsSummary(
            distance_7d_sum=latest.get("distance_7d_sum"),
            hsr_7d_sum=latest.get("hsr_7d_sum"),
            sprint_7d_sum=latest.get("sprint_7d_sum"),
            accdec_7d_sum=latest.get("accdec_7d_sum"),
            max_speed_28d=latest.get("max_speed_28d"),
            gps_days_7d=latest.get("gps_days_7d"),
            last_date=last.get("date"),
            last_distance_m=last.get("total_distance_m"),
            last_max_speed_kmh=last.get("max_speed_kmh"),
        )

    @staticmethod
    def _age(birth: date | None, day: date) -> int | None:
        if not birth:
            return None
        return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))

    def _player(self, player_id: str) -> tuple[Row, schemas.Team]:
        player = self.repository.player(player_id)
        if player is None:
            raise NotFound(player_id)
        return player, self.team(player["team_id"])

    def profile(self, player_id: str, day: date | None) -> schemas.PlayerProfile:
        player, team = self._player(player_id)
        day = self._resolve_date(team, day)
        rows = self.repository.daily(day - timedelta(days=27), day, player_id=player_id)
        today = rows[-1] if rows and rows[-1]["date"] == day else None
        active_from = day - timedelta(days=self.active_days - 1)
        alerts = self.repository.alerts(active_from, day, player_id=player_id)
        signals = self.repository.signals(active_from, day, player_id=player_id)
        active = sorted(
            self._alerts(alerts, signals, {player_id: player}),
            key=lambda alert: (LEVEL_RANK[alert.level], alert.date),
            reverse=True,
        )
        episodes = self.repository.episodes(player_id=player_id)
        current_episode = next(
            (
                episode
                for episode in episodes
                if today and episode["episode_id"] == today["injury_episode_id"]
            ),
            None,
        )
        last_week = [row for row in rows if row["date"] > day - timedelta(days=self.no_data_days)]
        has_activity = any(
            row["has_session"] or row["wellness_reported"] or row.get("has_gps")
            for row in last_week
        )
        attention = active[0].level if active else ("normal" if has_activity else "no_data")
        condition = self._condition(today, rows)
        latest = rows[-1] if rows else {}
        since_session = latest.get("days_since_last_session")
        last_session = (
            latest["date"]
            if latest.get("has_session")
            else latest["date"] - timedelta(days=int(since_session))
            if since_session is not None
            else None
        )
        updates = [
            row["date"]
            for row in rows
            if row["has_session"] or row["wellness_reported"] or row.get("has_gps")
        ]
        identity = self._identity(player)
        shirt = player.get("shirt_number")
        result = schemas.PlayerProfile(
            player=schemas.PlayerInfo(
                player_id=player_id,
                player_code=player["player_code"],
                player_name=identity["player_name"],
                team_id=team.team_id,
                team_name=team.name,
                first_date=player["first_date"],
                last_date=player["last_date"],
                observed_days=player["observed_days"],
                past_episodes=sum(1 for episode in episodes if episode["start_date"] <= day),
                photo_url=identity["photo_url"],
                shirt_number=int(shirt) if shirt is not None else None,
                position=player.get("position"),
                position_label=identity["position_label"],
                age=self._age(player.get("birth_date"), day),
                height_cm=player.get("height_cm"),
                weight_kg=player.get("weight_kg"),
                dominant_foot_label=vocabulary.FOOT_LABELS.get(player.get("dominant_foot") or ""),
                last_session_date=last_session,
                last_update_date=max(updates) if updates else None,
            ),
            date=day,
            in_observed_period=player["first_date"] <= day <= player["last_date"],
            attention_level=attention,
            condition=condition,
            condition_label=vocabulary.CONDITION_LABELS[condition],
            complaint_areas=self._areas(current_episode["body_areas"]) if current_episode else [],
            complaint_since=current_episode["start_date"] if current_episode else None,
            active_alert=active[0] if active else None,
            wellness=[self._reading(metric, rows, day) for metric in vocabulary.WELLNESS_METRICS],
            load=schemas.LoadSummary(
                daily_load=today["daily_load"] if today else None,
                day_state=today.get("day_state") if today else None,
                day_state_label=vocabulary.DAY_STATE_LABELS.get(today.get("day_state") or "")
                if today
                else None,
                load_7d=self._reading("load_7d_sum", rows, day),
                **self._load_context(latest),
                load_28d_sum=latest.get("load_28d_sum"),
                acwr=latest.get("acwr"),
                monotony_7d=latest.get("monotony_7d"),
                sessions_7d=latest.get("sessions_7d"),
                minutes_7d=latest.get("minutes_7d"),
                rpe_mean_7d=latest.get("rpe_mean_7d"),
                days_since_last_session=latest.get("days_since_last_session"),
                gps=self._gps_summary(rows),
            ),
            questionnaire=self._questionnaire(latest or None),
            monitoring_profile=self._monitoring_profile(player_id),
        )
        # Resumen del seguimiento (procedencia separada: seguimiento / predicción / contexto).
        streaks = {
            signal.metric: signal.streak
            for alert in active
            if alert.date == day
            for signal in alert.signals
        }
        result.summary = build_summary(
            SummaryContext(
                player_id=player_id,
                day=day,
                wellness=result.wellness,
                metrics=self.metrics,
                load=result.load,
                condition=result.condition,
                complaint_areas=result.complaint_areas,
                active_alert=result.active_alert,
                questionnaire=result.questionnaire,
                recovery=self.prediction(player_id, day, "recovery"),
                readiness=self.prediction(player_id, day, "readiness"),
                streaks=streaks,
                range_k=self.range_k,
            )
        )
        return result

    @staticmethod
    def _load_context(latest: Row) -> dict:
        """Métricas de carga con nombre explícito (no "carga habitual" a secas)."""

        def get(key):
            value = latest.get(key)
            return None if value is None else float(value)

        def count(key):
            value = get(key)
            return None if value is None else int(round(value))

        known_7, known_28 = count("load_7d_known_days"), count("load_28d_known_days")
        windows = get("load_7d_usual_weeks")
        weeks = max(1, round(windows / 7)) if windows else None
        usual, ratio = get("load_7d_usual"), get("load_7d_vs_usual_ratio")
        weekly_28, acwr, load_7d = get("load_28d_weekly_mean"), get("acwr"), get("load_7d_sum")
        num = language.number
        metrics = [
            schemas.LoadMetric(
                key="load_7d",
                label="Carga últimos 7 días",
                value=load_7d,
                value_text=f"{num(load_7d, 0)} UA" if load_7d is not None else "Sin dato",
                detail=f"{known_7} de 7 días con dato" if known_7 is not None else None,
                help=vocabulary.LOAD_HELP["load_7d"],
            ),
            schemas.LoadMetric(
                key="load_7d_usual",
                label="Carga semanal habitual",
                value=usual,
                value_text=f"{num(usual, 0)} UA" if usual is not None else "Sin referencia",
                detail=(
                    f"Referencia individual · ~{weeks} semanas válidas"
                    if usual is not None and weeks
                    else "Menos de 4 semanas completas sin molestias"
                ),
                help=vocabulary.LOAD_HELP["load_7d_usual"],
            ),
            schemas.LoadMetric(
                key="load_7d_vs_usual_ratio",
                label="Respecto a su referencia",
                value=ratio,
                value_text=f"{num(ratio, 2)} ×" if ratio is not None else "—",
                detail=(
                    None
                    if ratio is not None
                    else "Requiere 6 de 7 días con dato"
                    if (known_7 or 0) < LOAD_COMPARABLE_DAYS
                    else "Sin referencia individual suficiente"
                ),
                help=vocabulary.LOAD_HELP["load_7d_vs_usual_ratio"],
            ),
            schemas.LoadMetric(
                key="load_28d_weekly_mean",
                label="Promedio semanal últimos 28 días",
                value=weekly_28,
                value_text=f"{num(weekly_28, 0)} UA" if weekly_28 is not None else "Sin dato",
                detail=f"{known_28} de 28 días con dato" if known_28 is not None else None,
                help=vocabulary.LOAD_HELP["load_28d_weekly_mean"],
            ),
            schemas.LoadMetric(
                key="ratio_7_28",
                label="Ratio 7:28",
                value=acwr,
                value_text=num(acwr, 2) if acwr is not None else "—",
                detail=None,
                help=vocabulary.LOAD_HELP["ratio_7_28"],
            ),
        ]
        return {
            "load_7d_known_days": known_7,
            "load_7d_usual": usual,
            "load_7d_usual_weeks": weeks,
            "load_7d_vs_usual_ratio": ratio,
            "load_28d_weekly_mean": weekly_28,
            "load_28d_known_days": known_28,
            "metrics": metrics,
        }

    def _range(self, row: Row, metric: str, prefix: str) -> schemas.RangePoint:
        usual, spread = row.get(f"{prefix}_usual"), row.get(f"{prefix}_usual_std")
        info = self._metric_info(metric)
        low = high = None
        if usual is not None and spread is not None:
            low, high = usual - self.range_k * spread, usual + self.range_k * spread
            if info.get("min") is not None:
                low = max(low, info["min"])
            if info.get("max") is not None:
                high = min(high, info["max"])
        return schemas.RangePoint(value=row.get(metric), usual=usual, low=low, high=high)

    PERIOD_DAYS = {"7d": 7, "28d": 28, "3m": 91}

    def series(
        self, player_id: str, day: date | None, days: int, period: str | None = None
    ) -> schemas.PlayerSeries:
        _, team = self._player(player_id)
        day = self._resolve_date(team, day)
        if period == "season":
            # Temporada = desde el inicio de temporada del año de la fecha consultada.
            month = self.rules.get("season_start_month", 1)
            year = day.year if day.month >= month else day.year - 1
            start = date(year, month, 1)
        else:
            start = day - timedelta(days=self.PERIOD_DAYS.get(period or "", days) - 1)
        rows = self.repository.daily(start, day, player_id=player_id)
        levels = {
            alert["date"]: alert["level"]
            for alert in self.repository.alerts(start, day, player_id=player_id)
        }
        points = [
            schemas.SeriesPoint(
                date=row["date"],
                daily_load=row["daily_load"],
                day_state=row.get("day_state"),
                session_minutes=row["session_minutes"],
                n_sessions=row["n_sessions"],
                rpe_mean=row["rpe_mean"],
                load_7d=self._range(row, "load_7d_sum", "load_7d"),
                atl_7d=row["atl_7d"],
                ctl_28d=row["ctl_28d"],
                ctl_42d=row["ctl_42d"],
                acwr=row["acwr"],
                monotony_7d=row["monotony_7d"],
                wellness={
                    metric: self._range(row, metric, metric)
                    for metric in vocabulary.WELLNESS_METRICS
                },
                in_injury_episode=row["in_injury_episode"],
                injury_reported=row["injury_reported"],
                illness_reported=row["illness_reported"],
                team_match_day=row["team_match_day"],
                alert_level=levels.get(row["date"]),
                total_distance_m=row.get("total_distance_m"),
                hsr_distance_m=row.get("hsr_distance_m"),
                max_speed_kmh=row.get("max_speed_kmh"),
            )
            for row in rows
        ]
        references = self.run.get("catalog", {}).get("team_references", {})
        band = references.get(team.team_id, {}).get("load_7d_sum")
        return schemas.PlayerSeries(
            player_id=player_id,
            date_from=start,
            date_to=day,
            points=points,
            load_7d_team_reference=schemas.ReferenceBand(**band) if band else None,
        )

    def timeline(self, player_id: str, day: date | None, days: int) -> schemas.Timeline:
        _, team = self._player(player_id)
        day = self._resolve_date(team, day)
        start = day - timedelta(days=days - 1)
        events: list[schemas.TimelineEvent] = []
        daily = self.repository.daily(start, day, player_id=player_id)
        events += self._state_runs(daily)
        for row in daily:
            if row["team_match_day"]:
                detail = "Día de partido del equipo."
                if row["match_reported"]:
                    detail = (
                        f"Valoración del jugador · equipo {row['team_performance']:.0f}/10 · "
                        f"ataque {row['offensive_performance']:.0f}/10 · "
                        f"defensa {row['defensive_performance']:.0f}/10."
                    )
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="match",
                        title="Partido",
                        detail=detail,
                        tone="neutral",
                    )
                )
            if row["has_session"]:
                sessions = "sesión" if row["n_sessions"] == 1 else "sesiones"
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="session",
                        title=f"Entrenamiento · {row['daily_load']:.0f} UA",
                        detail=(
                            f"{row['n_sessions']} {sessions} · {row['session_minutes']:.0f} min · "
                            f"RPE medio {row['rpe_mean']:.1f}".replace(".", ",")
                        ),
                        tone="neutral",
                    )
                )
            if row["injury_onset"]:
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="episode_start",
                        title="Inicio de episodio de molestias",
                        detail=(
                            "Primer reporte tras más de "
                            f"{self.rules.get('episode_gap_days', 7)} días sin molestias."
                        ),
                        tone="priority",
                    )
                )
            if row["injury_reported"]:
                severity = self.severities.get(row["injury_max_severity"], "")
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="complaint",
                        title=f"Molestia reportada ({severity})",
                        detail=", ".join(self._areas(row["injury_areas"])).capitalize() + ".",
                        tone="priority" if row["injury_max_severity"] == "major" else "attention",
                    )
                )
            if row["illness_reported"]:
                symptoms = [
                    self.symptoms.get(item, item) for item in row["illness_symptoms"].split(";")
                ]
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="illness",
                        title="Síntomas de enfermedad",
                        detail=", ".join(symptoms).capitalize() + ".",
                        tone="attention",
                    )
                )
        alerts = self.repository.alerts(start, day, player_id=player_id)
        for alert in alerts:
            events.append(
                schemas.TimelineEvent(
                    date=alert["date"],
                    kind="alert",
                    title=f"Alerta · {alert['title']}",
                    detail=alert["explanation"],
                    tone=alert["level"],
                    source="seguimiento",
                )
            )
        actions = self.repository.alert_actions([alert["alert_id"] for alert in alerts])
        for items in actions.values():
            for row in items:
                action = self._action(row)
                detail = " · ".join(
                    part for part in (action.action, action.note, f"por {action.author}") if part
                )
                events.append(
                    schemas.TimelineEvent(
                        date=action.created_at.date(),
                        kind="staff_action",
                        title=f"Staff · {action.status_label}",
                        detail=detail,
                        tone="neutral",
                        source="staff",
                    )
                )
        if self._status("recovery").get("available"):
            for row in self.repository.model_outputs(player_id, start, day, "recovery"):
                if row["level"] != "elevated":
                    continue
                events.append(
                    schemas.TimelineEvent(
                        date=row["date"],
                        kind="prediction",
                        title="Recuperación prevista · Atención para el día siguiente",
                        detail=(
                            f"Percentil {int(row['percentile'])} de las puntuaciones de "
                            "validación (no es una probabilidad)."
                        ),
                        tone="attention",
                        source="modelo",
                    )
                )
        order = {
            "episode_start": 0,
            "complaint": 1,
            "illness": 2,
            "alert": 3,
            "staff_action": 4,
            "prediction": 5,
            "match": 6,
            "session": 7,
            "rest": 8,
            "no_data": 9,
        }
        events.sort(key=lambda event: (-event.date.toordinal(), order[event.kind]))
        return schemas.Timeline(player_id=player_id, date_from=start, date_to=day, events=events)

    @staticmethod
    def _state_runs(daily: list[Row]) -> list[schemas.TimelineEvent]:
        """Tramos de descanso del equipo y de días sin dato, agrupados para no saturar."""
        labels = {
            "team_rest": (
                "rest",
                "Descanso del equipo",
                "Ni él ni la plantilla registraron sesión.",
            ),
            "no_data": (
                "no_data",
                "Sin dato",
                "El equipo entrenó y él no registró sesión: carga desconocida (no es 0).",
            ),
        }
        events: list[schemas.TimelineEvent] = []
        run: list[Row] = []

        def close():
            if not run:
                return
            kind, title, detail = labels[run[0]["day_state"]]
            days_count = len(run)
            events.append(
                schemas.TimelineEvent(
                    date=run[-1]["date"],
                    date_to=run[-1]["date"],
                    kind=kind,
                    title=f"{title} · {days_count} {'día' if days_count == 1 else 'días'}",
                    detail=(
                        detail
                        if days_count == 1
                        else f"Del {run[0]['date']:%d/%m} al {run[-1]['date']:%d/%m}. {detail}"
                    ),
                    tone="neutral",
                )
            )
            run.clear()

        for row in daily:
            state = row.get("day_state")
            if state in labels and (not run or run[-1]["day_state"] == state):
                run.append(row)
                continue
            close()
            if state in labels:
                run.append(row)
        close()
        return events

    def injuries(self, player_id: str, day: date | None) -> schemas.InjuryHistory:
        _, team = self._player(player_id)
        day = self._resolve_date(team, day)
        episodes = [
            schemas.InjuryEpisode(
                episode_id=episode["episode_id"],
                start_date=episode["start_date"],
                end_date=min(episode["end_date"], day),
                duration_days=(min(episode["end_date"], day) - episode["start_date"]).days + 1,
                n_report_days=episode["n_report_days"],
                body_areas=self._areas(episode["body_areas"]),
                max_severity=episode["max_severity"],
                severity_label=self.severities.get(episode["max_severity"], ""),
                onset_observed=episode["onset_observed"],
                open_at_date=episode["start_date"] <= day <= episode["end_date"],
            )
            for episode in self.repository.episodes(player_id=player_id)
            if episode["start_date"] <= day
        ]
        return schemas.InjuryHistory(
            player_id=player_id,
            date=day,
            episodes=episodes,
            note=(
                "Episodios: reportes de dolor separados por "
                f"{self.rules.get('episode_gap_days', 7)} días o menos. "
                "No son diagnósticos; el final es el último reporte."
            ),
        )

    # ------------------------------------------------------------- modelo y meta
    def _status(self, model_type: str) -> dict:
        statuses = self.run.get("catalog", {}).get("model_statuses") or {}
        if model_type in statuses:
            return statuses[model_type]
        return self.model_status if model_type == "injury" else {"status": "none"}

    def _model_highlights(self, team_id: str, day: date) -> int:
        """Jugadores en Atención mañana en algún modelo aprobado (0 si no hay salidas)."""
        players = set()
        for kind in ("recovery", "readiness"):
            if not self._status(kind).get("available"):
                continue
            for row in self.repository.team_model_outputs(team_id, day, kind):
                if row["level"] == "elevated":
                    players.add(row["player_id"])
        return len(players)

    def prediction_ranking(
        self, team_id: str, day: date | None, model_type: str
    ) -> schemas.PredictionRanking:
        """Ranking de jugadores de un modelo APROBADO, por prioridad predictiva.

        Un modelo no aprobado (p. ej. lesión) nunca devuelve filas: se informa de su estado."""
        team = self.team(team_id)
        day = self._resolve_date(team, day)
        status = self._status(model_type)
        state = status.get("status", "none")
        base = {
            "model_type": model_type,
            "title": vocabulary.MODEL_TITLES[model_type],
            "question": vocabulary.MODEL_QUESTIONS[model_type],
            "status": state,
            "status_label": vocabulary.MODEL_STATUS_LABELS[state],
            "date": day,
            "horizon_label": "Mañana" if model_type != "injury" else "Próximos 7 días",
        }
        if not status.get("available"):
            reason = (
                vocabulary.INJURY_MODEL_STATEMENT
                if model_type == "injury"
                else vocabulary.PREDICTION_REASONS.get(status.get("reason") or "", None)
            )
            return schemas.PredictionRanking(
                **base, available=False, reason=reason, rows=[], counts={}
            )
        players = {row["player_id"]: row for row in self.repository.players(team_id)}
        levels = vocabulary.LEVEL_LABELS[model_type]
        rows = []
        for output in self.repository.team_model_outputs(team_id, day, model_type):
            player = players.get(output["player_id"])
            if player is None:
                continue
            factors = output.get("factors") or []
            if isinstance(factors, str):
                factors = json.loads(factors)
            identity = self._identity(player)
            rows.append(
                schemas.RankingRow(
                    player_id=player["player_id"],
                    player_code=player["player_code"],
                    player_name=identity["player_name"],
                    photo_url=identity["photo_url"],
                    position_label=identity["position_label"],
                    team_name=team.name,
                    level=output["level"],
                    level_label=levels.get(output["level"], output["level"]),
                    percentile=int(output["percentile"])
                    if output.get("percentile") is not None
                    else None,
                    data_coverage=output.get("data_coverage"),
                    data_coverage_label=vocabulary.COVERAGE_LABELS.get(
                        output.get("data_coverage") or ""
                    ),
                    factors=[
                        schemas.RankingFactor(
                            label=item["label"],
                            value_text=language.feature_value_text(
                                item.get("feature", ""), item.get("value"), self.metrics
                            ),
                            direction="up" if item["contribution"] > 0 else "down",
                        )
                        for item in factors[:3]
                    ],
                )
            )
        rows.sort(key=ranking_key)
        counts = {
            level: sum(1 for row in rows if row.level == level)
            for level in ("elevated", "moderate", "low", "insufficient_data")
        }
        return schemas.PredictionRanking(
            **base, available=True, reason=None, rows=rows, counts=counts
        )

    def predictions_overview(self) -> schemas.PredictionsOverview:
        catalog = self.run.get("catalog", {})
        statuses = {kind: self._status(kind) for kind in ("recovery", "readiness", "injury")}
        return predictions_page.build(catalog.get("model_overview") or {}, statuses)

    def prediction(
        self, player_id: str, day: date | None, model_type: str = "injury"
    ) -> schemas.PlayerPrediction:
        """Salida del modelo en la fecha. Nunca se inventa ni se reutiliza una salida
        antigua; sin modelo aprobado se informa del estado (experimental / no disponible)."""
        _, team = self._player(player_id)
        day = self._resolve_date(team, day)
        status = self._status(model_type)
        state = status.get("status", "none")
        common = {
            "model_type": model_type,
            "status": state,
            "title": vocabulary.MODEL_TITLES[model_type],
            "what_it_does": vocabulary.MODEL_WHAT_IT_DOES[model_type],
            "disclaimer": vocabulary.PREDICTION_DISCLAIMER,
            "model_name": vocabulary.MODEL_LABELS.get(status.get("model", ""), status.get("model")),
            "model_version": status.get("version"),
            "target": status.get("label") or status.get("target"),
            "horizon_days": status.get("horizon_days"),
        }
        outputs = (
            self.repository.model_outputs(player_id, day, day, model_type)
            if status.get("available")
            else []
        )
        if not outputs:
            reason = (
                (
                    f"no_output_{model_type}"
                    if f"no_output_{model_type}" in vocabulary.PREDICTION_REASONS
                    else "no_output"
                )
                if status.get("available")
                else status.get("reason") or "no_experiment"
            )
            return schemas.PlayerPrediction(
                available=False,
                status_label=vocabulary.MODEL_STATUS_LABELS[state],
                reason=vocabulary.PREDICTION_REASONS.get(reason, reason),
                **common,
            )
        output = outputs[-1]
        factors = output.get("factors") or []
        if isinstance(factors, str):
            factors = json.loads(factors)
        levels = vocabulary.LEVEL_LABELS[model_type]
        return schemas.PlayerPrediction(
            available=True,
            status_label=vocabulary.MODEL_STATUS_LABELS["approved"],
            reason=None,
            **{**common, "model_version": output["model_version"]},
            output_date=output["date"],
            level=output["level"],
            level_label=levels.get(output["level"]),
            percentile=int(output["percentile"]) if output.get("percentile") is not None else None,
            data_coverage=output.get("data_coverage"),
            data_coverage_label=vocabulary.COVERAGE_LABELS.get(output.get("data_coverage") or ""),
            factors=[
                schemas.PredictionFactor(
                    label=item["label"],
                    contribution=item["contribution"],
                    direction="up" if item["contribution"] > 0 else "down",
                    value=item.get("value"),
                    value_text=language.feature_value_text(
                        item.get("feature", ""), item.get("value"), self.metrics
                    ),
                    effect_label=(
                        "Aumenta la estimación"
                        if item["contribution"] > 0
                        else "Reduce la estimación"
                    ),
                )
                for item in factors
            ],
            prediction_text=vocabulary.PREDICTION_TEXT.get(model_type, {}).get(output["level"]),
            percentile_text=(
                language.percentile_text(int(output["percentile"]))
                if output.get("percentile") is not None and output["level"] != "insufficient_data"
                else None
            ),
            percentile_note=(
                language.percentile_note(int(output["percentile"]))
                if output.get("percentile") is not None and output["level"] != "insufficient_data"
                else None
            ),
        )

    def prediction_history(
        self, player_id: str, day: date | None, days: int, model_type: str = "injury"
    ) -> schemas.PredictionHistory:
        """Puntuaciones reales del modelo aprobado en el tiempo + eventos reales."""
        _, team = self._player(player_id)
        day = self._resolve_date(team, day)
        start = day - timedelta(days=days - 1)
        status = self._status(model_type)
        outputs = (
            self.repository.model_outputs(player_id, start, day, model_type)
            if status.get("available")
            else []
        )
        if model_type == "injury":
            events = [
                episode["start_date"]
                for episode in self.repository.episodes(player_id=player_id)
                if start <= episode["start_date"] <= day
            ]
        else:
            # Alineación t → t+1: el evento se marca en el día de la predicción si el
            # resultado REAL del día siguiente fue positivo (mismo target que el modelo).
            events = [row["date"] for row in outputs if row.get("observed_outcome") is True]
        return schemas.PredictionHistory(
            model_type=model_type,
            status=status.get("status", "none"),
            available=bool(outputs),
            points=[
                schemas.PredictionPoint(
                    date=row["date"],
                    score=row["score"],
                    percentile=int(row["percentile"])
                    if row.get("percentile") is not None
                    else None,
                    level=row["level"],
                    observed_outcome=_outcome(row.get("observed_outcome")),
                )
                for row in outputs
            ],
            events=events,
            event_label=vocabulary.HISTORY_EVENT_LABELS[model_type],
            method_note=self._history_note(status),
            explanation=(
                schemas.HistoryExplanation(**vocabulary.HISTORY_EXPLANATION[model_type])
                if model_type in vocabulary.HISTORY_EXPLANATION
                else None
            ),
        )

    @staticmethod
    def _history_note(status: dict) -> str | None:
        history = status.get("history")
        if not history:
            return None
        better = history["pr_auc"] > history["baseline_pr_auc"]
        comparison = vocabulary.HISTORY_COMPARISON[better].format(
            pr_auc=f"{history['pr_auc']:.2f}".replace(".", ","),
            baseline=f"{history['baseline_pr_auc']:.2f}".replace(".", ","),
        )
        return vocabulary.HISTORY_METHOD_NOTE.format(
            first_month=history["first_month"], comparison=comparison
        )

    def backtest(self, player_id: str, episode_id: str) -> schemas.Backtest:
        """Los 7 días previos a una molestia pasada: datos, señales, alertas y modelo."""
        episode = next(
            (
                e
                for e in self.repository.episodes(player_id=player_id)
                if e["episode_id"] == episode_id
            ),
            None,
        )
        if episode is None:
            raise NotFound(episode_id)
        onset = episode["start_date"]
        start = onset - timedelta(days=7)
        end = onset - timedelta(days=1)
        rows = {row["date"]: row for row in self.repository.daily(start, end, player_id=player_id)}
        signals = defaultdict(list)
        for signal in self.repository.signals(start, end, player_id=player_id):
            signals[signal["date"]].append(self._signal_label(signal))
        alerts = {
            a["date"]: a["level"] for a in self.repository.alerts(start, end, player_id=player_id)
        }
        status = self._status("injury")
        outputs = (
            {o["date"]: o for o in self.repository.model_outputs(player_id, start, end, "injury")}
            if status.get("available")
            else {}
        )
        days = []
        for offset in range(7):
            current = start + timedelta(days=offset)
            row = rows.get(current, {})
            output = outputs.get(current)
            days.append(
                schemas.BacktestDay(
                    date=current,
                    daily_load=row.get("daily_load"),
                    readings={
                        m: row.get(m) for m in ("readiness", "fatigue", "soreness", "sleep_quality")
                    },
                    signals=signals.get(current, []),
                    alert_level=alerts.get(current),
                    model_score_percentile=int(output["percentile"]) if output else None,
                )
            )
        state = status.get("status", "none")
        return schemas.Backtest(
            player_id=player_id,
            episode_id=episode_id,
            onset_date=onset,
            body_areas=self._areas(episode["body_areas"]),
            severity_label=self.severities.get(episode["max_severity"], ""),
            days=days,
            model_status=state,
            model_note=vocabulary.BACKTEST_MODEL_NOTE[state],
        )

    @staticmethod
    def _model_cautions(dataset: dict | None) -> list[str]:
        cautions = ["Es un experimento evaluado, no un diagnóstico ni una probabilidad de lesión."]
        if dataset:
            cautions.append(
                f"Muestra pequeña: {dataset['positives']} jugador-días positivos en "
                f"{dataset['players_with_positives']} jugadores."
            )
        cautions.append(
            "El objetivo son molestias autorreportadas, condicionadas por quién responde."
        )
        return cautions

    def _model_insights_v3(self, summary: dict) -> schemas.ModelInsights:
        """Experimento de lesión de la iteración 3 (puerta v2: approved/experimental/rejected)."""
        temporal = summary["principal"]["rolling_origin"]
        lopo = summary["principal"]["leave_one_player_out"]
        best = summary["best_model"]
        status = summary["gates"][best]["status"]
        candidates = [
            schemas.ModelCandidate(
                name=name,
                label=vocabulary.MODEL_LABELS.get(name, name),
                kind="baseline" if name.startswith("baseline") else "model",
                pr_auc_temporal=metrics["pr_auc"],
                pr_auc_temporal_ci=temporal["bootstrap"][name]["pr_auc_ci95"],
                pr_auc_by_player=lopo["metrics"][name]["pr_auc"],
                pr_auc_by_player_ci=lopo["bootstrap"][name]["pr_auc_ci95"],
                roc_auc_temporal=metrics["roc_auc"],
                recall_top_temporal=metrics["episode_recall"] or 0.0,
                precision_top_temporal=metrics["precision_at_10"],
                selection_score=0.0,
            )
            for name, metrics in temporal["metrics"].items()
        ]
        dataset = summary["dataset"]
        horizons = [
            {
                "horizon_days": int(h),
                "positives": None,
                "prevalence": None,
                "best_baseline": vocabulary.MODEL_LABELS["baseline_lesion_reciente"],
                "best_baseline_pr_auc": block["rolling_origin"]["baseline_lesion_reciente"][
                    "pr_auc"
                ],
                "best_model": vocabulary.MODEL_LABELS["regresion_logistica"],
                "best_model_pr_auc": block["rolling_origin"]["regresion_logistica"]["pr_auc"],
            }
            for h, block in summary["horizons"].items()
        ]
        base = temporal["best_baseline"]
        headline = {
            "approved": "Modelo de lesión aprobado",
            "experimental": "Modelo de lesión experimental: no disponible para uso operativo",
            "rejected": "El modelo de lesión no supera de forma fiable a la regla simple",
        }[status]
        conclusion = (
            f"Mejor modelo: {vocabulary.MODEL_LABELS.get(best, best).lower()} "
            f"(PR-AUC {temporal['metrics'][best]['pr_auc']:.3f} temporal frente a "
            f"{temporal['metrics'][base]['pr_auc']:.3f} de "
            f"{vocabulary.MODEL_LABELS.get(base, base).lower()}). Anticipa "
            f"{temporal['metrics'][best]['episodes_detected']} de "
            f"{temporal['metrics'][best]['episodes_evaluated']} episodios revisando el 10 % "
            f"(la regla: {temporal['metrics'][base]['episodes_detected']}). Puerta de calidad v2: "
            f"{GATE_WORDS[status]}."
        )
        return schemas.ModelInsights(
            available=True,
            shown_in_product=status == "approved",
            headline=headline,
            conclusion=conclusion,
            target=summary["target"],
            horizon_days=summary["horizon_days"],
            rows=dataset["rows"],
            positives=dataset["positives"],
            prevalence=dataset["prevalence"],
            players_with_positives=dataset["players_with_positives"],
            best_baseline=base,
            selected=best,
            top_share=0.10,
            candidates=candidates,
            cautions=self._model_cautions(dataset),
            created_at=summary["created_at"],
            horizons=horizons,
            best_model=best,
            registry_version=(summary.get("registry") or {}).get("version"),
        )

    def model_insights(self) -> schemas.ModelInsights:
        summary = self.repository.model_run()
        if summary and "principal" in summary:
            return self._model_insights_v3(summary)
        if not summary:
            return schemas.ModelInsights(
                available=False,
                shown_in_product=False,
                headline="Todavía no hay un experimento de modelo cargado",
                conclusion="La aplicación se apoya en la monitorización individual.",
                cautions=self._model_cautions(None),
            )
        temporal = summary["primary"]["rolling_origin"]
        by_player = summary["primary"]["leave_one_player_out"]
        candidates = [
            schemas.ModelCandidate(
                name=name,
                label=vocabulary.MODEL_LABELS.get(name, name),
                kind="baseline" if name.startswith("baseline") else "model",
                pr_auc_temporal=temporal["metrics"][name]["pr_auc"],
                pr_auc_temporal_ci=temporal["bootstrap"][name]["pr_auc_ci95"],
                pr_auc_by_player=by_player["metrics"][name]["pr_auc"],
                pr_auc_by_player_ci=by_player["bootstrap"][name]["pr_auc_ci95"],
                roc_auc_temporal=temporal["metrics"][name]["roc_auc"],
                recall_top_temporal=temporal["metrics"][name]["recall_top"],
                precision_top_temporal=temporal["metrics"][name]["precision_top"],
                selection_score=summary["selection_matrix"][name]["total"],
            )
            for name in summary["candidates"]
        ]
        shown = bool(summary["shown_in_product"])
        best_baseline = vocabulary.MODEL_LABELS.get(temporal["best_baseline"], "")
        if shown:
            headline = "Modelo experimental: prioridad de revisión"
            conclusion = (
                "El modelo supera al mejor baseline fuera de muestra en las dos validaciones. "
                "Se muestra como ayuda para ordenar la revisión, nunca como probabilidad de lesión."
            )
        else:
            headline = "El modelo no supera de forma fiable a las reglas simples"
            conclusion = (
                f"Con solo {summary['primary']['dataset']['positives']} jugador-días positivos, "
                "ningún modelo mejora de forma consistente al mejor baseline "
                f"({best_baseline.lower()}) en las dos validaciones. Por eso la aplicación no "
                "muestra puntuaciones de modelo y se apoya en la monitorización individual."
            )
        factors = [
            schemas.ModelFactor(label=item["label"], direction=item["direction"])
            for item in summary["explainability"]["logistic_coefficients"][:6]
        ]
        dataset = summary["primary"]["dataset"]
        horizons = []
        blocks = {summary["horizon_days"]: (dataset, temporal["metrics"])}
        for key, block in summary.get("other_horizons", {}).items():
            blocks[int(key[1:])] = (block["dataset"], block["rolling_origin"])
        for horizon, (data, metrics) in sorted(blocks.items()):
            baselines = {n: v["pr_auc"] for n, v in metrics.items() if n.startswith("baseline")}
            models = {n: v["pr_auc"] for n, v in metrics.items() if not n.startswith("baseline")}
            best_b, best_m = max(baselines, key=baselines.get), max(models, key=models.get)
            horizons.append(
                {
                    "horizon_days": horizon,
                    "positives": data["positives"],
                    "prevalence": data["prevalence"],
                    "best_baseline": vocabulary.MODEL_LABELS.get(best_b, best_b),
                    "best_baseline_pr_auc": baselines[best_b],
                    "best_model": vocabulary.MODEL_LABELS.get(best_m, best_m),
                    "best_model_pr_auc": models[best_m],
                }
            )
        return schemas.ModelInsights(
            horizons=horizons,
            best_model=summary.get("best_model"),
            registry_version=(summary.get("registry") or {}).get("version"),
            available=True,
            shown_in_product=shown,
            headline=headline,
            conclusion=conclusion,
            target=summary["target"],
            horizon_days=summary["horizon_days"],
            rows=dataset["rows"],
            positives=dataset["positives"],
            prevalence=dataset["prevalence"],
            players_with_positives=dataset["players_with_positives"],
            best_baseline=temporal["best_baseline"],
            selected=summary["selected"],
            top_share=summary["top_share"],
            candidates=candidates,
            factors=factors,
            cautions=self._model_cautions(dataset),
            created_at=summary["created_at"],
        )

    def _limitations(self) -> list[str]:
        """Limitaciones con cifras calculadas sobre los datos cargados."""
        players = self.repository.players()
        with_episodes = {episode["player_id"] for episode in self.repository.episodes()}
        return [
            "Las molestias son autorreportadas (dolor leve o importante por zona); "
            "no son diagnósticos médicos.",
            f"Solo {len(with_episodes)} de {len(players)} jugadores reportaron alguna molestia.",
            "Sin cuestionario no hay señal de bienestar.",
            "Las reglas de señales y alertas son heurísticas de producto, no umbrales clínicos.",
        ]

    def meta(self) -> schemas.Meta:
        run = self.run
        return schemas.Meta(
            source=run.get("source_info", {}),
            pipeline={
                "version": run.get("pipeline_version"),
                "finished_at": run.get("finished_at"),
                "rows": {**run.get("gold", {}), **run.get("monitoring", {})},
            },
            rules=self.rules,
            metrics=self.metrics,
            not_available=vocabulary.NOT_AVAILABLE,
            limitations=self._limitations(),
            data_dictionary=[
                schemas.DictionaryEntry(**entry) for entry in self.repository.data_dictionary()
            ],
        )
