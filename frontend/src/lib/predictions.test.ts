/** Tests de Predicciones: percentil (nunca probabilidad) y marcadores del histórico. */
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  EVENT_MARKER_Y,
  dateForTeam,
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

test("otro equipo se mira en su fecha por defecto salvo que el usuario elija una válida", () => {
  const teamB = {
    first_date: "2020-01-09",
    last_date: "2021-12-27",
    default_date: "2021-11-09",
  };
  assert.equal(
    dateForTeam(teamB, { date: "2021-12-31", isDefaultDate: true }),
    "2021-11-09",
  );
  assert.equal(
    dateForTeam(teamB, { date: "2021-10-01", isDefaultDate: false }),
    "2021-10-01",
  );
  assert.equal(
    dateForTeam(teamB, { date: "2021-12-31", isDefaultDate: false }),
    "2021-11-09",
  );
});
