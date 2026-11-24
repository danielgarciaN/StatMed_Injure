/** Formato de números y fechas en español y vocabulario de la interfaz (centralizado). */
import type { AttentionLevel, MetricReading } from "../types/index.ts";

const MONTHS = [
  "ene", "feb", "mar", "abr", "may", "jun",
  "jul", "ago", "sep", "oct", "nov", "dic",
];
const WEEKDAYS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

/** Las fechas de la API son días naturales (YYYY-MM-DD): se tratan sin zona horaria. */
export function parseDay(iso: string): Date {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

export function formatDay(iso: string, withYear = true): string {
  const date = parseDay(iso);
  const text = `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]}`;
  return withYear ? `${text} ${date.getUTCFullYear()}` : text;
}

export function formatWeekday(iso: string): string {
  return `${WEEKDAYS[parseDay(iso).getUTCDay()]} ${formatDay(iso, false)}`;
}

export function daysBetween(fromIso: string, toIso: string): number {
  return Math.round(
    (parseDay(toIso).getTime() - parseDay(fromIso).getTime()) / 86_400_000,
  );
}

export function formatNumber(
  value: number | null | undefined,
  decimals = 1,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toLocaleString("es-ES", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatDelta(
  value: number | null | undefined,
  decimals = 1,
): string {
  if (value === null || value === undefined) return "—";
  const text = formatNumber(Math.abs(value), decimals);
  if (Number(text.replace(",", ".")) === 0) return "sin cambio";
  return `${value > 0 ? "+" : "−"}${text}`;
}

/** Nivel de SEGUIMIENTO (qué revisar), distinto del ESTADO físico del jugador. */
export const ATTENTION_LABELS: Record<AttentionLevel, string> = {
  priority: "Prioridad",
  attention: "Revisar",
  normal: "Normal",
  no_data: "Sin datos recientes",
};

/** Decimales con los que se enseña cada métrica. */
export function metricDecimals(metric: string): number {
  return metric === "load_7d_sum" || metric === "days_since_last_injury" ? 0 : 1;
}

/** Unidad corta que acompaña a un valor de señal o métrica. */
export function metricUnit(metric: string): string {
  if (metric === "load_7d_sum") return " UA";
  if (metric === "sleep_duration_h") return " h";
  if (metric === "days_since_last_injury") return " días";
  return "";
}

/** Iniciales de un nombre visible ("Jugador A07" -> "A07"; "Pedro Gil" -> "PG"). */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/);
  if (words[0] === "Jugador" && words[1]) return words[1].slice(0, 3);
  return words
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase() ?? "")
    .join("");
}

/**
 * Frase de ESTADO de una lectura ("Más dolor muscular de lo habitual"). La decide la API
 * con la definición central de cada métrica: el frontend nunca interpreta la orientación.
 */
export function readingSummary(reading: MetricReading): string {
  return reading.state_label || "Sin dato";
}

export type ReadingTone = "attention" | "favorable" | "normal" | "muted";

/** Color semántico: verde = mejor estado, ámbar = peor estado, neutro = estable. */
export function readingTone(reading: MetricReading): ReadingTone {
  switch (reading.tone) {
    case "unfavorable":
      return "attention";
    case "favorable":
      return "favorable";
    case "neutral":
      return "normal";
    default:
      return "muted";
  }
}

export const TREND_LABELS = {
  up: "al alza",
  down: "a la baja",
  stable: "estable",
} as const;
