"""Public API DTOs; independent of SQL driver and data source."""

from datetime import date as Date
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

AvailabilityStatus = Literal["available", "modified", "partial", "unavailable", "injured"]
AlertLevel = Literal["low", "medium", "high"]
AlertStatus = Literal["pending", "reviewed", "dismissed"]


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_id: UUID
    created_at: datetime
    updated_at: datetime


class Player(Record):
    external_id: str
    display_name: str
    position: str | None = None
    birth_date: Date | None = None
    birth_year: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    dominant_foot: str | None = None
    photo_url: str | None = None
    active: bool = True


class Session(Record):
    external_id: str
    date: Date
    session_type: Literal["training", "match", "recovery", "gym", "other"]
    duration_minutes: float | None = None
    team: str | None = None


class SessionMetric(Record):
    player_id: UUID
    session_id: UUID
    date: Date
    minutes: float | None = None
    total_distance: float | None = None
    high_speed_distance: float | None = None
    sprint_distance: float | None = None
    sprint_count: int | None = None
    max_speed: float | None = None
    accelerations: int | None = None
    decelerations: int | None = None
    rpe: float | None = None
    session_rpe: float | None = None


class Wellness(Record):
    player_id: UUID
    date: Date
    fatigue: float | None = None
    sleep_quality: float | None = None
    muscle_soreness: float | None = None
    stress: float | None = None
    recovery: float | None = None
    wellness_score: float | None = None
    scale_name: str | None = None


class Availability(Record):
    player_id: UUID
    date: Date
    status: AvailabilityStatus
    notes: str | None = None


class Injury(Record):
    player_id: UUID
    start_date: Date
    end_date: Date | None = None
    body_area: str | None = None
    injury_type: str | None = None
    mechanism: str | None = None
    severity: str | None = None
    days_lost: int | None = None
    recurrence: bool | None = None


class Alert(Record):
    player_id: UUID
    occurred_at: datetime
    alert_type: str
    severity: AlertLevel
    metric: str | None = None
    current_value: float | None = None
    baseline_value: float | None = None
    deviation: float | None = None
    reason: str
    status: AlertStatus
    review_priority: int | None = None
    rule_version: str | None = None
    reviewed_at: datetime | None = None


class PhysicalTest(Record):
    player_id: UUID
    date: Date
    test_type: str
    value: float | None = None
    unit: str | None = None
    protocol: str | None = None


class DerivedMetric(Record):
    player_id: UUID
    date: Date
    metric: str
    value: float | None = None
    unit: str | None = None
    window_days: int
    window_start: Date
    window_end: Date
    available_at: datetime
    computation_version: str
    parameters: dict[str, Any]


class Source(BaseModel):
    id: UUID
    name: str
    kind: Literal["synthetic", "club", "open_science"]
    description: str
    license: str | None = None


class TeamPlayer(BaseModel):
    player_id: UUID
    display_name: str
    position: str | None
    photo_url: str | None
    availability: AvailabilityStatus | None
    availability_date: Date | None
    workload: float | None
    workload_date: Date | None
    workload_change: float | None = None
    fatigue: float | None
    wellness: float | None
    soreness: float | None
    wellness_date: Date | None
    active_alerts: int
    highest_alert_level: AlertLevel | None
    review_priority: int | None = None


class TeamOverview(BaseModel):
    as_of: Date
    sources: list[Source]
    players: list[TeamPlayer]
