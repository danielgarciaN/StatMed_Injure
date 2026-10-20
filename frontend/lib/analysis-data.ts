import {
  dailyValues,
  mean,
  series,
  shiftDate,
  type History,
  type Period,
  type SeriesPoint,
} from "./monitoring.ts";
import { periodStart } from "./monitoring.ts";
import type { PhysicalTest } from "../types/index";

/** Call per metric/protocol/unit/side. One latest recorded result per calendar day. */
export function physicalTestSeries(
  tests: PhysicalTest[],
  end: string,
  period: Period,
): SeriesPoint[] {
  const byDate = new Map(
    [...tests]
      .sort((a, b) => a.recorded_at.localeCompare(b.recorded_at))
      .filter((row) => row.date <= end)
      .map((row) => [row.date, row.value]),
  );
  const points: SeriesPoint[] = [];
  for (
    let date = periodStart(end, period);
    date <= end;
    date = shiftDate(date, 1)
  ) {
    const previous = [...byDate]
      .filter(([day]) => day < date && day >= shiftDate(date, -28))
      .map(([, value]) => value);
    const baseline = previous.length >= 3 ? mean(previous) : null;
    const sd =
      baseline == null
        ? null
        : Math.sqrt(
            previous.reduce((sum, value) => sum + (value - baseline) ** 2, 0) /
              previous.length,
          );
    points.push({
      date,
      value: byDate.get(date) ?? null,
      baseline,
      range:
        baseline != null && sd != null ? [baseline - sd, baseline + sd] : null,
      observations: previous.length,
    });
  }
  return points;
}

/** Calendar rolling mean including current day. Missing days are not rest/zero. */
export function rollingLoad(history: History, end: string, days: number) {
  const rows = dailyValues(history, "session_rpe").filter(
    (row) =>
      row.date >= shiftDate(end, 1 - days) &&
      row.date <= end &&
      row.value != null,
  );
  return {
    value: rows.length === days ? mean(rows.map((row) => row.value)) : null,
    observedDays: rows.length,
    requiredDays: days,
  };
}
export function loadEvolution(history: History, end: string, period: Period) {
  const daily = series(history, "session_rpe", end, period);
  const rolling = (days: number): SeriesPoint[] =>
    daily.map((point) => ({
      date: point.date,
      value: rollingLoad(history, point.date, days).value,
      baseline: null,
      range: null,
      observations: rollingLoad(history, point.date, days).observedDays,
    }));
  return { daily, rolling7: rolling(7), rolling28: rolling(28) };
}
