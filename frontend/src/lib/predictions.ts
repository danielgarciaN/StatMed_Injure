/** Lógica pura de Predicciones (con tests): percentil en lenguaje sencillo y marcadores. */
import type { PredictionHistory } from "../types/index.ts";

/** Altura fija del marcador de evento: pegado al eje, nunca parece una puntuación. */
export const EVENT_MARKER_Y = 3;

export function percentileSentence(
  percentile: number | null | undefined,
): string | null {
  if (percentile == null) return null;
  if (percentile >= 50)
    return `Entre el ${Math.max(100 - percentile, 1)} % de valores más elevados de la validación. No es una probabilidad.`;
  return "En la mitad baja de los valores de la validación. No es una probabilidad.";
}

/**
 * Datos del histórico: percentil de cada predicción (t) y, si al día siguiente ocurrió el
 * evento, un marcador en la MISMA fecha t (alineación predicción(t) ↔ resultado(t+1)).
 */
export function historyChartData(
  history: Pick<PredictionHistory, "points" | "events">,
) {
  const events = new Set(history.events);
  return history.points
    .map((point) => ({
      date: point.date,
      percentile: point.percentile ?? null,
      event: events.has(point.date) ? EVENT_MARKER_Y : null,
    }))
    .sort((a, b) => a.date.localeCompare(b.date));
}
