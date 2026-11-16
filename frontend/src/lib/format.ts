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

export const ATTENTION_LABELS: Record<AttentionLevel, string> = {
  priority: "Prioridad",
  attention: "Atención",
  normal: "Normal",
  no_data: "Sin datos recientes",
};

/** Decimales con los que se enseña cada métrica. */
export function metricDecimals(metric: string): number {
  return metric === "load_7d_sum" ? 0 : 1;
}

/**
 * Frase corta sobre una lectura, en lenguaje de staff (sin jerga estadística).
 * En bienestar, por debajo del rango = peor; en carga, por encima = más carga.
 */
export function readingSummary(reading: MetricReading): string {
  switch (reading.status) {
    case "no_data":
      return "Sin respuesta reciente";
    case "no_reference":
      return "Sin referencia suficiente";
    case "below":
      return reading.higher_is_better
        ? "Peor que su rango habitual"
        : "Por debajo de su rango habitual";
    case "above":
      return reading.higher_is_better
        ? "Mejor que su rango habitual"
        : "Por encima de su rango habitual";
    default:
      return "Dentro de su rango habitual";
  }
}

/** Tono semántico de una lectura: solo es "atención" cuando el cambio es desfavorable. */
export function readingTone(
  reading: MetricReading,
): "normal" | "attention" | "muted" {
  if (reading.status === "no_data" || reading.status === "no_reference")
    return "muted";
  const unfavourable = reading.higher_is_better
    ? reading.status === "below"
    : reading.status === "above";
  return unfavourable ? "attention" : "normal";
}

export const TREND_LABELS = {
  up: "al alza",
  down: "a la baja",
  stable: "estable",
} as const;
