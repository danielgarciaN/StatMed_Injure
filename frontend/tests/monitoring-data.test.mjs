import assert from "node:assert/strict";
import test from "node:test";
import {
  ageAt,
  attention,
  currentMetric,
  dailyValues,
  events,
  percentChange,
  periodStart,
  series,
  shiftDate,
  workload,
} from "../lib/monitoring.ts";

test("age follows calendar birthdays and absent or future birthdates stay unknown", () => {
  assert.equal(ageAt("2000-10-18", "2026-10-17"), 25);
  assert.equal(ageAt("2000-10-18", "2026-10-18"), 26);
  assert.equal(ageAt(null, "2026-10-18"), null);
  assert.equal(ageAt("2027-01-01", "2026-10-18"), null);
});

const history = (metrics = [], wellness = []) => ({ metrics, wellness });
test("physical speed uses daily maximum while exposure remains a sum", () => {
  const data = history([
    { date: "2026-10-01", max_speed: 28, sprint_distance: 100 },
    { date: "2026-10-01", max_speed: 31, sprint_distance: 150 },
    { date: "2026-10-02", max_speed: null, sprint_distance: null },
  ]);
  assert.equal(dailyValues(data, "max_speed")[0].value, 31);
  assert.equal(dailyValues(data, "sprint_distance")[0].value, 250);
  assert.equal(dailyValues(data, "max_speed").length, 1);
});
test("daily load sums multiple sessions, preserves zero and never fills missing days", () => {
  const data = history([
    { date: "2026-10-01", session_rpe: 100 },
    { date: "2026-10-01", session_rpe: 200 },
    { date: "2026-10-03", session_rpe: 0 },
  ]);
  assert.equal(dailyValues(data, "session_rpe")[0].value, 300);
  const points = series(data, "session_rpe", "2026-10-07", "7");
  assert.equal(points[1].value, null);
  assert.equal(points[2].value, 0);
  assert.equal(workload(data, "2026-10-07", 7).baseline, null);
  assert.equal(workload(data, "2026-10-07", 7).days, 2);
});
test("baseline uses only preceding days, not current or future values", () => {
  const data = history(
    [10, 20, 30, 900, 9999].map((value, i) => ({
      date: shiftDate("2026-10-01", i),
      session_rpe: value,
    })),
  );
  const point = series(data, "session_rpe", "2026-10-04", "7").at(-1);
  assert.equal(point.baseline, 20);
  assert.equal(point.observations, 3);
  assert.ok(point.range[0] < 20 && point.range[1] > 20);
  assert.equal(
    series(data, "session_rpe", "2026-10-03", "7").at(-1).baseline,
    null,
  );
});
test("weekly comparison needs two complete, non-overlapping windows", () => {
  const data = history(
    Array.from({ length: 14 }, (_, i) => ({
      date: shiftDate("2026-10-01", i),
      session_rpe: i < 7 ? 100 : 200,
    })),
  );
  const load = workload(data, "2026-10-14", 7);
  assert.deepEqual(load, { value: 1400, baseline: 700, change: 100, days: 7 });
  assert.equal(
    workload(history(data.metrics.slice(1)), "2026-10-14", 7).change,
    null,
  );
  assert.equal(percentChange(20, 0), null);
  assert.equal(percentChange(0, 100), -100);
});
test("questionnaires with different scales never share a baseline", () => {
  const data = history(
    [],
    [1, 2, 3, 8].map((value, i) => ({
      date: shiftDate("2026-10-01", i),
      fatigue: value,
      scale_name: i < 3 ? "one-to-five" : "one-to-ten",
    })),
  );
  assert.equal(currentMetric(data, "fatigue", "2026-10-04").baseline, null);
  assert.equal(currentMetric(data, "wellness_score", "2026-10-04").value, null);
});
test("attention is based only on recorded pending alerts, independent of metric magnitude", () => {
  assert.equal(
    attention([{ severity: "high", status: "dismissed" }]),
    "normal",
  );
  assert.equal(
    attention([{ severity: "low", status: "pending" }]),
    "attention",
  );
  assert.equal(attention([{ severity: "high", status: "pending" }]), "high");
  assert.equal(attention([], false), "unknown");
});
test("season handles year boundary; empty history stays empty; availability events are changes", () => {
  assert.equal(periodStart("2026-02-01", "season"), "2025-07-01");
  assert.equal(workload(history(), "2026-10-14", 7).value, null);
  const timeline = events({
    metrics: [],
    wellness: [],
    alerts: [],
    injuries: [],
    availability: [
      { id: "1", date: "2026-10-01", status: "available" },
      { id: "2", date: "2026-10-02", status: "available" },
      { id: "3", date: "2026-10-03", status: "modified" },
    ],
  });
  assert.equal(timeline.length, 2);
  assert.equal(timeline[0].title, "Modificado");
});
