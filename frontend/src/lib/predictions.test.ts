/** Tests de Predicciones: percentil (nunca probabilidad) y marcadores del histórico. */
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  EVENT_MARKER_Y,
  historyChartData,
  percentileSentence,
} from "./predictions.ts";

test("el percentil se explica sin presentarlo como probabilidad", () => {
  assert.equal(
    percentileSentence(94),
    "Entre el 6 % de valores más elevados de la validación. No es una probabilidad.",
  );
  assert.match(percentileSentence(30) ?? "", /mitad baja/);
  assert.equal(percentileSentence(null), null);
  assert.doesNotMatch(percentileSentence(94) ?? "", /94 %/);
});

test("los eventos reales son marcadores bajos en el día de la predicción, no barras 0–100", () => {
  const data = historyChartData({
    points: [
      {
        date: "2021-11-02",
        score: 0.2,
        percentile: 40,
        level: "low",
        observed_outcome: false,
      },
      {
        date: "2021-11-01",
        score: 0.6,
        percentile: 95,
        level: "elevated",
        observed_outcome: true,
      },
    ],
    events: ["2021-11-01"],
  });
  assert.deepEqual(
    data.map((d) => d.date),
    ["2021-11-01", "2021-11-02"],
  );
  assert.equal(data[0].event, EVENT_MARKER_Y);
  assert.ok(EVENT_MARKER_Y < 10); // pegado al eje: no se confunde con una puntuación
  assert.equal(data[1].event, null);
});
