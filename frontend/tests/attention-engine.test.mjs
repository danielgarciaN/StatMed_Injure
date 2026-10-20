import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  deriveFeatures,
  deriveSignals,
  demoAlerts,
  DEMO_RULES,
} from "../lib/attention-engine.ts";
import { assignTeams } from "../lib/teams.ts";
const rules = { ...DEMO_RULES, metrics: ["fatigue"] };
const history = {
  metrics: [],
  wellness: Array.from({ length: 8 }, (_, i) => ({
    date: `2026-10-${String(i + 1).padStart(2, "0")}`,
    fatigue: i === 7 ? 5 : 2 + (i % 2),
    scale_name: "demo-1-5",
  })),
};
test("features exclude current/future records and preserve scale and sample size", () => {
  const feature = deriveFeatures(history, "2026-10-08", rules)[0];
  assert.equal(feature.sampleDays, 7);
  assert.equal(feature.baseline, 17 / 7);
  assert.equal(feature.current, 5);
  assert.equal(feature.through, "2026-10-07");
  const future = {
    ...history,
    wellness: [
      ...history.wellness,
      { date: "2026-10-09", fatigue: 1000, scale_name: "demo-1-5" },
    ],
  };
  assert.deepEqual(deriveFeatures(future, "2026-10-08", rules), [feature]);
  const otherScale = {
    ...history,
    wellness: history.wellness.map((row, i) => ({
      ...row,
      scale_name: i < 3 ? "other-scale" : row.scale_name,
    })),
  };
  assert.deepEqual(deriveSignals(otherScale, "2026-10-08", rules), []);
});
test("no signal for missing, constant or insufficient references; thresholds configurable", () => {
  assert.deepEqual(deriveSignals(history, "2026-10-07", rules), []);
  assert.deepEqual(deriveSignals(history, "2026-10-09", rules), []);
  const flat = {
    ...history,
    wellness: history.wellness.map((row, i) => ({
      ...row,
      fatigue: i === 7 ? 5 : 0,
    })),
  };
  const feature = deriveFeatures(flat, "2026-10-08", rules)[0];
  assert.equal(feature.percentChange, null);
  assert.equal(feature.zScore, null);
  assert.deepEqual(deriveSignals(flat, "2026-10-08", rules), []);
  assert.equal(deriveSignals(history, "2026-10-08", rules).length, 1);
  assert.equal(
    deriveSignals(history, "2026-10-08", { ...rules, standardDeviations: 100 })
      .length,
    0,
  );
  assert.throws(() =>
    deriveSignals(history, "2026-10-08", { ...rules, minimumDays: 0 }),
  );
});
test("alerts derive from observations, are explicit demos, never clinical high and disabled for real data", () => {
  const player = { id: "p1", source_id: "s1" };
  assert.deepEqual(demoAlerts(player, history, "2026-10-08", false), []);
  const alerts = demoAlerts(
    player,
    { ...history, alerts: [{ severity: "high" }] },
    "2026-10-08",
    true,
    rules,
  );
  assert.equal(alerts.length, 1);
  assert.equal(alerts[0].severity, "low");
  assert.equal(alerts[0].engine_mode, "demo");
  assert.equal(alerts[0].signals[0].baseline, 17 / 7);
  assert.deepEqual(demoAlerts(player, history, "2026-10-07", true, rules), []);
});
test("synthetic teams have disjoint membership; real players are never assigned invented teams", () => {
  const fixture = JSON.parse(
    readFileSync(new URL("../../data/samples/synthetic.json", import.meta.url)),
  );
  const demo = assignTeams(fixture.players, true);
  assert.equal(
    demo.players.filter((player) => player.team_id === "demo-a").length,
    6,
  );
  assert.equal(
    demo.players.filter((player) => player.team_id === "demo-b").length,
    5,
  );
  const real = assignTeams(fixture.players, false);
  assert.equal(real.teams.length, 1);
  assert.ok(real.players.every((player) => player.team_id === "unassigned"));
  assert.equal(
    assignTeams([...fixture.players].reverse(), true).players.find(
      (player) => player.external_id === "P001",
    ).team_id,
    "demo-a",
  );
});
