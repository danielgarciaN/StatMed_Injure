/** Tests de la lógica crítica del frontend: formato de estados y tabla de plantilla. */
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  daysBetween,
  formatDay,
  formatDelta,
  formatNumber,
  readingSummary,
  readingTone,
} from "./format.ts";
import { filterAndSortSquad } from "./squad.ts";
import type { MetricReading, PlayerSummary } from "../types/index.ts";

function reading(overrides: Partial<MetricReading> = {}): MetricReading {
  return {
    metric: "fatigue",
    label: "Fatiga",
    scale: "1-5",
    higher_is_better: true,
    value: 3,
    value_date: "2021-09-01",
    usual: 3,
    usual_low: 2.5,
    usual_high: 3.5,
    delta: 0,
    recent_mean: 3,
    trend: "stable",
    status: "within",
    ...overrides,
  };
}

function player(code: string, overrides: Partial<PlayerSummary> = {}): PlayerSummary {
  return {
    player_id: `TeamA-${code}`,
    player_code: code,
    player_name: `Jugador ${code}`,
    photo_url: null,
    position: null,
    position_label: null,
    attention_level: "normal",
    condition: "no_issues",
    condition_label: "Sin incidencias",
    complaint_areas: [],
    complaint_since: null,
    load: reading({ metric: "load_7d_sum", higher_is_better: false, value: 1000 }),
    fatigue: reading(),
    readiness: reading({ metric: "readiness" }),
    soreness: reading({ metric: "soreness" }),
    sleep_quality: reading({ metric: "sleep_quality" }),
    wellness_score: 3,
    wellness_score_usual: 3,
    active_alerts: 0,
    alert_title: null,
    alert_categories: [],
    last_report_date: "2021-09-01",
    questionnaire: { completed: 7, expected: 7 },
    ...overrides,
  };
}

test("las fechas se formatean en español sin desplazarse por zona horaria", () => {
  assert.equal(formatDay("2021-12-31"), "31 dic 2021");
  assert.equal(formatDay("2021-01-01", false), "1 ene");
  assert.equal(daysBetween("2021-02-27", "2021-03-02"), 3);
});

test("los números usan coma decimal y un guion cuando no hay dato", () => {
  assert.equal(formatNumber(3.25, 1), "3,3");
  assert.equal(formatNumber(null), "—");
  assert.equal(formatDelta(-1.2), "−1,2");
  assert.equal(formatDelta(0.01), "sin cambio");
});

test("en bienestar, por debajo del rango es desfavorable; por encima no", () => {
  const below = reading({ status: "below", value: 1 });
  assert.equal(readingTone(below), "attention");
  assert.equal(readingSummary(below), "Peor que su rango habitual");
  assert.equal(readingTone(reading({ status: "above", value: 5 })), "normal");
});

test("en carga, lo desfavorable es estar por encima del rango", () => {
  const load = reading({ metric: "load_7d_sum", higher_is_better: false, status: "above" });
  assert.equal(readingTone(load), "attention");
  assert.equal(readingSummary(load), "Por encima de su rango habitual");
  assert.equal(readingTone({ ...load, status: "below" }), "normal");
});

test("sin dato o sin referencia nunca se pinta como alerta", () => {
  assert.equal(readingTone(reading({ status: "no_data", value: null })), "muted");
  assert.equal(readingSummary(reading({ status: "no_reference" })), "Sin referencia suficiente");
});

test("la plantilla se ordena por prioridad de revisión por defecto", () => {
  const squad = [
    player("A03"),
    player("A02", { attention_level: "attention", active_alerts: 1 }),
    player("A01", { attention_level: "no_data" }),
    player("A04", { attention_level: "priority", active_alerts: 2 }),
  ];
  const codes = filterAndSortSquad(squad, "", "all", "priority").map((item) => item.player_code);
  assert.deepEqual(codes, ["A04", "A02", "A01", "A03"]);
});

test("buscar y filtrar por nivel de atención", () => {
  const squad = [player("A01"), player("B07", { attention_level: "priority" })];
  assert.equal(filterAndSortSquad(squad, "b07", "all", "name").length, 1);
  assert.equal(filterAndSortSquad(squad, "", "priority", "name")[0].player_code, "B07");
  assert.equal(filterAndSortSquad(squad, "zz", "all", "name").length, 0);
});

test("al ordenar, los jugadores sin dato van al final", () => {
  const squad = [
    player("A01", { wellness_score: null }),
    player("A02", { wellness_score: 4 }),
    player("A03", { wellness_score: 2 }),
  ];
  const codes = filterAndSortSquad(squad, "", "all", "wellness").map((item) => item.player_code);
  assert.deepEqual(codes, ["A03", "A02", "A01"]);
});
