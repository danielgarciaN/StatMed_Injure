import { mean, type SeriesPoint } from "./monitoring.ts";

/** Calendar-week display only. Daily observations and references remain unchanged. */
export function weeklyDisplay(
  data: SeriesPoint[],
): (SeriesPoint & { from: string; days: number; observed: number })[] {
  const groups = new Map<string, SeriesPoint[]>();
  for (const point of data) {
    const day = new Date(`${point.date}T12:00:00Z`);
    day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
    const key = day.toISOString().slice(0, 10);
    const group = groups.get(key) ?? [];
    group.push(point);
    groups.set(key, group);
  }
  return [...groups.values()].map((points) => {
    const observed = points.filter((p) => p.value != null).length;
    // Incomplete weeks stay absent in the chart; daily values remain in the table.
    const complete = observed === points.length;
    const ranges = points.map((p) => p.range);
    const range: [number, number] | null = ranges.every((r) => r != null)
      ? [mean(ranges.map((r) => r![0]))!, mean(ranges.map((r) => r![1]))!]
      : null;
    return {
      date: points.at(-1)!.date,
      from: points[0].date,
      days: points.length,
      observed,
      value: complete ? mean(points.map((p) => p.value)) : null,
      baseline: points.every((p) => p.baseline != null)
        ? mean(points.map((p) => p.baseline))
        : null,
      range,
      observations: Math.min(...points.map((p) => p.observations)),
    };
  });
}
