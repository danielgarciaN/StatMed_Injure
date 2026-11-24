"""Iteración 5: interpretación por estado, carga explícita, resumen, alertas y predicción."""

import os

os.environ["DATA_SOURCE"] = "files"

import pytest  # noqa: E402
from app import schemas  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories.files import FilesRepository  # noqa: E402
from app.services import language  # noqa: E402
from app.services.summary import SummaryContext, build_summary  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TOKEN = "t" * 40
SORENESS = {
    "metric_key": "soreness",
    "display_name": "Dolor muscular",
    "higher_is_better": True,
    "unit": "",
    "minimal_change": 0.5,
    "worse_state": "más dolor muscular",
    "better_state": "menos dolor muscular",
    "scale_max": 5,
}
LOAD = {**SORENESS, "metric_key": "load_7d_sum", "higher_is_better": None, "unit": "UA"}


@pytest.fixture(scope="module")
def client(pipeline_output):
    repository = FilesRepository(pipeline_output["dir"])
    settings = Settings(data_source="files", api_access_token=TOKEN, _env_file=None)
    with TestClient(create_app(settings, repository)) as test_client:
        test_client.headers["Authorization"] = f"Bearer {TOKEN}"
        yield test_client


@pytest.fixture(scope="module")
def team(client):
    return client.get("/api/v1/teams").json()[0]


# ------------------------------------------------------------------ lenguaje


def test_state_not_number_in_language():
    direction = language.interpret(SORENESS, -1.3, outside_range=True)
    assert direction == "worsening"
    assert language.change_label(SORENESS, -1.3, direction) == "Peor · 1,3 puntos"
    assert language.state_label(SORENESS, direction, "below") == "Más dolor muscular de lo habitual"
    assert language.tone(direction, "below") == "unfavorable"
    assert language.interpret(SORENESS, -1.3, outside_range=False) == "stable"
    assert language.tone("higher", "above") == "unfavorable"
    assert language.change_label(LOAD, 900, "higher") == "Más carga · 900 UA"


def test_percentile_is_never_a_probability():
    text = language.percentile_text(94)
    assert text.startswith("Esta estimación está entre el 6 % de valores más elevados")
    assert "probabilidad" not in text
    assert language.percentile_note(94) == "No significa un 94 % de probabilidad."
    assert "mitad baja" in language.percentile_text(30)


def test_factor_values_use_state_language():
    metrics = {"soreness": SORENESS}
    text = language.feature_value_text("soreness_z_today", -1.5, metrics)
    assert text.startswith("Más dolor muscular que lo habitual")
    assert language.feature_value_text("soreness", 2.0, metrics) == "2 / 5"
    assert language.feature_value_text("rpe_mean", 8.4, metrics) == "8,4 / 10"


def test_variants_are_deterministic():
    first = language.wellness_sentence(SORENESS, 1, "p1", "2021-01-01")
    assert first == language.wellness_sentence(SORENESS, 1, "p1", "2021-01-01")
    produced = {language.wellness_sentence(SORENESS, 1, f"p{i}", "d") for i in range(40)}
    assert len(produced) > 1  # hay variedad natural entre jugadores


# ------------------------------------------------------------------ resumen


def _reading(direction, status="below"):
    return schemas.MetricReading(
        metric="soreness",
        label="Dolor muscular",
        scale="1–5",
        higher_is_better=True,
        value=2,
        value_date="2021-01-10",
        usual=3.3,
        usual_low=2.8,
        usual_high=3.8,
        delta=-1.3,
        recent_mean=2.5,
        trend="down",
        status=status,
        raw_change=-1.3,
        health_direction=direction,
        state_label="",
        tone="unfavorable",
    )


def _load(**extra):
    reading = _reading("stable", "within").model_copy(update={"metric": "load_7d_sum"})
    return schemas.LoadSummary(
        daily_load=None,
        load_7d=reading,
        load_28d_sum=None,
        acwr=None,
        monotony_7d=None,
        sessions_7d=None,
        minutes_7d=None,
        rpe_mean_7d=None,
        days_since_last_session=None,
        **extra,
    )


def _context(**extra):
    base = {
        "player_id": "p1",
        "day": "2021-01-10",
        "wellness": [_reading("worsening")],
        "metrics": {"soreness": SORENESS},
        "load": _load(load_7d_known_days=4),
        "condition": "no_issues",
        "complaint_areas": [],
        "active_alert": None,
        "questionnaire": schemas.Questionnaire(completed=7, expected=7),
        "recovery": None,
    }
    return SummaryContext(**{**base, **extra})


def test_summary_is_deterministic_and_keeps_sources_apart():
    first = build_summary(_context())
    assert first == build_summary(_context())
    sources = {item.source for item in first.what}
    assert "prediccion" not in sources  # la predicción va aparte, en "mañana"
    assert any("dolor muscular" in item.text.lower() for item in first.what)
    assert any(item.source == "contexto" and "4 de 7" in item.text for item in first.what)
    assert "Sensaciones musculares y zonas con molestias" in first.checks


def test_summary_never_gives_clinical_orders():
    summary = build_summary(_context(condition="complaint_major", complaint_areas=["rodilla"]))
    text = " ".join([*(i.text for i in summary.what), *summary.checks]).lower()
    for forbidden in ("reducir", "no debe", "debe entrenar", "suspender", "diagnóstico de"):
        assert forbidden not in text
    assert summary.what[0].text.startswith("Molestia importante reportada")


def test_summary_without_findings_says_so():
    summary = build_summary(_context(wellness=[_reading("stable", "within")], load=_load()))
    assert summary.what[0].text.startswith("Sin cambios relevantes")
    assert summary.tomorrow is None


# ------------------------------------------------------------------ API


def test_profile_has_summary_and_explicit_load_metrics(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    profile = client.get(f"/api/v1/players/{squad[0]['player_id']}").json()
    assert profile["summary"]["what"]
    keys = [m["key"] for m in profile["load"]["metrics"]]
    assert keys == [
        "load_7d",
        "load_7d_usual",
        "load_7d_vs_usual_ratio",
        "load_28d_weekly_mean",
        "ratio_7_28",
    ]
    labels = [m["label"] for m in profile["load"]["metrics"]]
    assert len(set(labels)) == len(labels) and "Carga semanal habitual" in labels
    for reading in profile["wellness"]:
        assert reading["state_label"]
        if reading["health_direction"] == "worsening":
            assert reading["tone"] == "unfavorable"


def test_alert_workflow_is_manual_and_append_only(client, team):
    alerts = client.get(f"/api/v1/teams/{team['team_id']}/alerts?days=60").json()["alerts"]
    alert_id = alerts[0]["alert_id"]
    assert client.get(f"/api/v1/alerts/{alert_id}").json()["status"] == "pending"
    missing_author = {"status": "in_follow_up", "author": "  "}
    assert client.post(f"/api/v1/alerts/{alert_id}/actions", json=missing_author).status_code == 422
    bad = {"status": "closed", "author": "DG"}
    assert client.post(f"/api/v1/alerts/{alert_id}/actions", json=bad).status_code == 422
    step = {"status": "in_follow_up", "author": "DG", "action": "Conversación", "note": "Sueño"}
    first = client.post(f"/api/v1/alerts/{alert_id}/actions", json=step)
    assert first.status_code == 200 and first.json()["status"] == "in_follow_up"
    done = {"status": "resolved", "author": "DG", "note": "Mejora"}
    detail = client.post(f"/api/v1/alerts/{alert_id}/actions", json=done).json()
    assert detail["status"] == "resolved" and detail["status_label"] == "Resuelta"
    assert [a["status"] for a in detail["actions"]] == ["in_follow_up", "resolved"]
    assert all(a["source"] == "staff" for a in detail["actions"])
    assert client.post("/api/v1/alerts/X99-20200101/actions", json=done).status_code == 404


def test_timeline_marks_no_data_and_staff_actions(client, team):
    squad = client.get(f"/api/v1/teams/{team['team_id']}/squad").json()["players"]
    kinds = set()
    for player in squad:
        events = client.get(f"/api/v1/players/{player['player_id']}/timeline?days=120").json()
        kinds |= {event["kind"] for event in events["events"]}
    assert "no_data" in kinds or "rest" in kinds


def test_predictions_overview_contract(client):
    overview = client.get("/api/v1/predictions").json()
    keys = [card["key"] for card in overview["cards"]]
    assert keys == ["monitoring", "recovery", "readiness", "injury"]
    monitoring = overview["cards"][0]
    assert monitoring["kind"] == "estadistico" and monitoring["status"] == "active"
    injury = overview["cards"][-1]
    assert not injury["available_for_use"] or injury["status"] == "approved"
