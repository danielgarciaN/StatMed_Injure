import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import catalog from "../mocks/catalog.json" with { type: "json" };
import { demoExtras } from "../mocks/adapter.ts";
import { demoAlerts } from "../lib/attention-engine.ts";
import { series } from "../lib/monitoring.ts";
import { weeklyDisplay } from "../lib/chart-periods.ts";
const data = JSON.parse(
  readFileSync(new URL("../../data/samples/synthetic.json", import.meta.url)),
);
const sessions = new Map(data.sessions.map((s) => [s.id, s]));
function history(key) {
  const id = catalog.players[key].id;
  return {
    metrics: data.player_session_metrics
      .filter((r) => r.player_id === id)
      .map((r) => ({ ...r, date: sessions.get(r.session_id).date })),
    wellness: data.wellness.filter((r) => r.player_id === id),
  };
}
test("25 distinct cases span 168 days; stable, accumulation, spike, reduction and missing differ", () => {
  assert.equal(data.players.length, 25);
  const stable = history("P001"),
    accumulation = history("P004"),
    spike = history("P023"),
    reduction = history("P018");
  assert.equal(stable.metrics.length, 168);
  assert.equal(new Set(stable.metrics.map((r) => r.session_rpe)).size, 1);
  assert.equal(
    demoAlerts(data.players[0], stable, catalog.asOf, true).length,
    0,
  );
  assert.ok(
    accumulation.metrics.at(-1).session_rpe >
      accumulation.metrics.at(-22).session_rpe,
  );
  assert.equal(spike.metrics.at(-2).session_rpe, 800);
  assert.equal(reduction.metrics.at(-1).session_rpe, 90);
  assert.ok(history("P011").metrics.length < 50);
  assert.equal(history("P025").metrics.length, 3);
  assert.ok(
    history("P002").wellness.at(-1).fatigue >
      history("P002").wellness.at(-5).fatigue,
  );
  assert.ok(
    history("P005").wellness.at(-1).sleep_quality <
      history("P005").wellness.at(-7).sleep_quality,
  );
  for (const [period, count] of [
    ["7", 7],
    ["28", 28],
    ["90", 90],
    ["season", 106],
  ])
    assert.equal(
      series(stable, "session_rpe", catalog.asOf, period).filter(
        (p) => p.value != null,
      ).length,
      count,
    );
});
test("supplementary mock tests and RTP are never attached to real, mixed or different fixture sources", () => {
  const p = data.players.find((p) => p.external_id === "P020");
  assert.equal(demoExtras(p, data.data_sources).physicalTests.length, 10);
  assert.equal(
    demoExtras(p, [{ ...data.data_sources[0], kind: "club" }]),
    undefined,
  );
  assert.equal(
    demoExtras(p, [...data.data_sources, { id: "real", kind: "club" }]),
    undefined,
  );
  assert.equal(demoExtras({ ...p, id: "other" }, data.data_sources), undefined);
});
test("weekly display averages complete calendar groups, keeps missing absent and real zero", () => {
  const points = series(history("P001"), "session_rpe", catalog.asOf, "90");
  const result = weeklyDisplay(points);
  assert.ok(result.length < 20);
  assert.ok(result.every((p) => p.value === 240));
  const modified = points.map((p, i) => ({
    ...p,
    value: i === 0 ? null : i === 8 ? 0 : p.value,
  }));
  const displayed = weeklyDisplay(modified);
  assert.equal(displayed[0].value, null);
  assert.ok(displayed.some((p) => p.value > 0 && p.value < 240));
  assert.equal(points[0].value, 240);
});
