import test from "node:test";
import assert from "node:assert/strict";
import {
  rollingLoad,
  loadEvolution,
  physicalTestSeries,
} from "../lib/analysis-data.ts";
import { dailyValues, shiftDate } from "../lib/monitoring.ts";

test("ATL/CTL require complete calendar windows, preserve recorded zero and exclude future days", () => {
  const history = {
    metrics: Array.from({ length: 42 }, (_, i) => ({
      date: shiftDate("2026-09-01", i),
      session_rpe: i ? 100 : 0,
    })),
    wellness: [],
  };
  assert.equal(rollingLoad(history, "2026-09-07", 7).value, 600 / 7);
  assert.equal(rollingLoad(history, "2026-09-07", 28).value, null);
  assert.equal(rollingLoad(history, "2026-09-28", 28).value, 2700 / 28);
  assert.equal(rollingLoad(history, "2026-10-12", 42).value, 4100 / 42);
  const gap = {
    ...history,
    metrics: history.metrics.filter((row) => row.date !== "2026-09-03"),
  };
  assert.equal(rollingLoad(gap, "2026-09-07", 7).value, null);
  assert.equal(
    loadEvolution(history, "2026-09-07", "7").rolling7.at(-1).value,
    600 / 7,
  );
});
test("distance intensity uses matched sessions and weighted duration, rejects incomplete/zero duration", () => {
  const history = {
    metrics: [
      { date: "2026-10-01", total_distance: 1000, minutes: 10 },
      { date: "2026-10-01", total_distance: 1000, minutes: 20 },
      { date: "2026-10-02", total_distance: 2000, minutes: null },
      { date: "2026-10-03", total_distance: 2000, minutes: 0 },
    ],
    wellness: [],
  };
  assert.equal(dailyValues(history, "distance_per_minute")[0].value, 2000 / 30);
  assert.equal(dailyValues(history, "mean_speed")[0].value, 2000 / 30 / 60);
  assert.equal(dailyValues(history, "mean_speed")[1].value, null);
  assert.equal(dailyValues(history, "mean_speed")[2].value, null);
});
test("physical test baseline excludes current/future days and uses last recorded daily revision", () => {
  const tests = [30, 32, 34, 40, 999].map((value, i) => ({
    date: shiftDate("2026-10-01", i),
    recorded_at: shiftDate("2026-10-01", i) + "T12:00:00Z",
    value,
  }));
  tests.push({
    date: "2026-10-02",
    recorded_at: "2026-10-02T18:00:00Z",
    value: 35,
  });
  const point = physicalTestSeries(tests, "2026-10-04", "7").at(-1);
  assert.equal(point.value, 40);
  assert.equal(point.baseline, 33);
  assert.equal(point.observations, 3);
  assert.equal(
    physicalTestSeries(tests, "2026-10-03", "7").at(-1).baseline,
    null,
  );
});
