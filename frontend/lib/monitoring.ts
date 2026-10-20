import type {
  Alert,
  Availability,
  Injury,
  Player,
  SessionMetric,
  TeamOverview,
  Wellness,
} from "../types/index";

export type History = { metrics: SessionMetric[]; wellness: Wellness[] };
export type PlayerHistory = History & {
  availability: Availability[];
  injuries: Injury[];
  alerts: Alert[];
  historicalAlerts?: Alert[];
};
export type Workspace = {
  overview: TeamOverview;
  players: Player[];
  alerts: Alert[];
  history: Record<string, History>;
};
export type Period = "7" | "28" | "90" | "season";
export type Attention = "high" | "attention" | "normal" | "unknown";
export type SeriesPoint = {
  date: string;
  value: number | null;
  baseline: number | null;
  range: [number, number] | null;
  observations: number;
};
export type MetricKey = keyof typeof METRICS;
export const METRICS = {
  readiness: {
    label: "Disposición para entrenar",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Disposición declarada; requiere escala y protocolo de origen.",
  },
  mood: {
    label: "Estado de ánimo",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Estado de ánimo en la escala de origen.",
  },
  distance_per_minute: {
    label: "Distancia/min",
    unit: "m/min",
    group: "metrics",
    aggregate: "mean",
    help: "Distancia total / minutos de las mismas sesiones. Requiere pares completos y minutos positivos.",
  },
  mean_speed: {
    label: "Velocidad media calculada",
    unit: "m/s",
    group: "metrics",
    aggregate: "mean",
    help: "Distancia / duración de sesión en segundos; no equivale a velocidad media en movimiento.",
  },
  sprint_distance: {
    label: "Distancia sprint",
    unit: "m",
    group: "metrics",
    aggregate: "sum",
    help: "Distancia sprint según el umbral de origen.",
  },
  sprint_count: {
    label: "Sprints",
    unit: "",
    group: "metrics",
    aggregate: "sum",
    help: "Número de sprints registrado.",
  },
  decelerations: {
    label: "Deceleraciones",
    unit: "",
    group: "metrics",
    aggregate: "sum",
    help: "Conteo según el dispositivo de origen.",
  },
  max_speed: {
    label: "Velocidad máxima",
    unit: "",
    group: "metrics",
    aggregate: "max",
    help: "Máximo de sesiones del día. Unidad no indicada en el registro; no es un test físico.",
  },
  session_rpe: {
    label: "Carga (AU)",
    unit: "AU",
    group: "metrics",
    aggregate: "sum",
    help: "Unidades arbitrarias de carga calculadas a partir del esfuerzo percibido y duración de las sesiones. sRPE: duración × RPE.",
  },
  rpe: {
    label: "RPE",
    unit: "",
    group: "metrics",
    aggregate: "mean",
    help: "Percepción del esfuerzo. Media de las sesiones del día en la escala de origen.",
  },
  fatigue: {
    label: "Fatiga",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Fatiga autodeclarada en la escala del cuestionario de origen.",
  },
  wellness_score: {
    label: "Bienestar",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Puntuación de la fuente. No se calcula un índice si está ausente.",
  },
  muscle_soreness: {
    label: "Molestias",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Molestias musculares declaradas; no equivale a un diagnóstico.",
  },
  total_distance: {
    label: "Distancia",
    unit: "m",
    group: "metrics",
    aggregate: "sum",
    help: "Distancia total de las sesiones del día.",
  },
  high_speed_distance: {
    label: "HSR",
    unit: "m",
    group: "metrics",
    aggregate: "sum",
    help: "Distancia a alta velocidad. Umbral según el protocolo de origen.",
  },
  accelerations: {
    label: "Aceleraciones",
    unit: "",
    group: "metrics",
    aggregate: "sum",
    help: "Número registrado; umbral según el dispositivo de origen.",
  },
  minutes: {
    label: "Minutos",
    unit: "min",
    group: "metrics",
    aggregate: "sum",
    help: "Tiempo registrado: suma de las sesiones del día.",
  },
  sleep_quality: {
    label: "Sueño",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Calidad del sueño en la escala de origen.",
  },
  stress: {
    label: "Estrés",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Estrés declarado en la escala de origen.",
  },
  recovery: {
    label: "Recuperación",
    unit: "",
    group: "wellness",
    aggregate: "mean",
    help: "Recuperación percibida en la escala de origen.",
  },
} as const;

const numberFormat = new Intl.NumberFormat("es-ES", {
  maximumFractionDigits: 1,
});
export const format = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" : numberFormat.format(value);
export const signed = (value: number | null | undefined) =>
  value == null ? "—" : `${value > 0 ? "+" : ""}${format(value)}`;
export const dateLabel = (date: string) =>
  new Intl.DateTimeFormat("es-ES", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(`${date.slice(0, 10)}T12:00:00Z`));
export const shiftDate = (date: string, days: number) =>
  new Date(Date.parse(`${date.slice(0, 10)}T12:00:00Z`) + days * 86400000)
    .toISOString()
    .slice(0, 10);
export const mean = (values: (number | null | undefined)[]) => {
  const valid = values.filter(
    (v): v is number => v != null && Number.isFinite(v),
  );
  return valid.length
    ? valid.reduce((sum, value) => sum + value, 0) / valid.length
    : null;
};
export const difference = (value: number | null, baseline: number | null) =>
  value == null || baseline == null ? null : value - baseline;
export const percentChange = (value: number | null, baseline: number | null) =>
  value == null || baseline == null || baseline === 0
    ? null
    : ((value - baseline) / Math.abs(baseline)) * 100;

export function ageAt(
  birthDate: string | null | undefined,
  date: string,
): number | null {
  if (!birthDate || birthDate > date) return null;
  return (
    Number(date.slice(0, 4)) -
    Number(birthDate.slice(0, 4)) -
    Number(date.slice(5) < birthDate.slice(5))
  );
}
export function periodStart(end: string, period: Period) {
  if (period !== "season") return shiftDate(end, -(Number(period) - 1));
  const year = Number(end.slice(0, 4)) - (Number(end.slice(5, 7)) < 7 ? 1 : 0);
  return `${year}-07-01`;
}
export function latestDate(history: History, fallback: string): string {
  return (
    [...history.metrics, ...history.wellness].reduce(
      (latest, row) => (row.date > latest ? row.date : latest),
      "",
    ) || fallback
  );
}
export function workspaceDate(workspace: Workspace): string {
  return (
    workspace.overview.players
      .flatMap((p) => [p.workload_date, p.wellness_date, p.availability_date])
      .filter((d): d is string => Boolean(d))
      .sort()
      .at(-1) ?? workspace.overview.as_of
  );
}
export function attention(alerts: Alert[], hasData = true): Attention {
  const pending = alerts.filter((a) => a.status === "pending");
  if (pending.some((a) => a.severity === "high")) return "high";
  if (pending.length) return "attention";
  return hasData ? "normal" : "unknown";
}
export const attentionLabel: Record<Attention, string> = {
  high: "Alta",
  attention: "Seguimiento",
  normal: "Sin cambios pendientes",
  unknown: "Sin datos",
};
export const availabilityLabel: Record<string, string> = {
  available: "Disponible",
  modified: "Modificado",
  partial: "Parcial",
  unavailable: "No disponible",
  injured: "Lesionado",
};
export const unavailable = (status: string | null | undefined) =>
  status === "unavailable" || status === "injured";
export const alertLevelLabel = { high: "Alta", medium: "Media", low: "Baja" };
export const alertStatusLabel = {
  pending: "Pendiente",
  reviewed: "Revisada",
  dismissed: "Descartada",
};
export function sortAlerts(alerts: Alert[]) {
  const severity = { high: 3, medium: 2, low: 1 };
  return [...alerts].sort(
    (a, b) =>
      Number(b.status === "pending") - Number(a.status === "pending") ||
      severity[b.severity] - severity[a.severity] ||
      (a.review_priority ?? Infinity) - (b.review_priority ?? Infinity) ||
      b.occurred_at.localeCompare(a.occurred_at),
  );
}
export function scaleLabel(wellness: Wellness[]) {
  const scales = [
    ...new Set(wellness.map((w) => w.scale_name).filter(Boolean)),
  ];
  if (scales.length > 1) return "Escalas mixtas · sin comparación";
  if (scales[0] === "demo-1-5-no-clinical-meaning") return "Escala demo 1–5";
  return scales[0] || "Escala no especificada";
}

// Aggregate sessions before comparing dates. Missing days are never zero-filled.
export function dailyValues(history: History, key: MetricKey) {
  if (key === "distance_per_minute" || key === "mean_speed") {
    const dates = [...new Set(history.metrics.map((row) => row.date))].sort();
    return dates.map((date) => {
      const rows = history.metrics.filter((row) => row.date === date);
      const valid = rows.every(
        (row) =>
          typeof row.total_distance === "number" &&
          Number.isFinite(row.total_distance) &&
          row.total_distance >= 0 &&
          typeof row.minutes === "number" &&
          Number.isFinite(row.minutes) &&
          row.minutes > 0,
      );
      return {
        date,
        scale: null,
        value: valid
          ? rows.reduce((sum, row) => sum + row.total_distance!, 0) /
            rows.reduce((sum, row) => sum + row.minutes!, 0) /
            (key === "mean_speed" ? 60 : 1)
          : null,
      };
    });
  }
  const spec = METRICS[key];
  const buckets = new Map<string, { values: number[]; scale: string | null }>();
  const rows = spec.group === "metrics" ? history.metrics : history.wellness;
  for (const row of rows) {
    const value = (row as unknown as Record<string, unknown>)[key];
    if (typeof value !== "number" || !Number.isFinite(value)) continue;
    const scale = "scale_name" in row ? (row.scale_name ?? null) : null;
    const bucket = buckets.get(row.date) ?? { values: [], scale };
    if (bucket.scale !== scale) bucket.scale = "mixed";
    bucket.values.push(value);
    buckets.set(row.date, bucket);
  }
  return [...buckets]
    .map(([date, { values, scale }]) => ({
      date,
      scale,
      value:
        scale === "mixed"
          ? null
          : spec.aggregate === "sum"
            ? values.reduce((a, b) => a + b, 0)
            : spec.aggregate === "max"
              ? Math.max(...values)
              : mean(values),
    }))
    .sort((a, b) => a.date.localeCompare(b.date));
}
export function series(
  history: History,
  key: MetricKey,
  end: string,
  period: Period,
): SeriesPoint[] {
  const daily = dailyValues(history, key);
  const byDate = new Map(daily.map((row) => [row.date, row]));
  const result: SeriesPoint[] = [];
  for (
    let date = periodStart(end, period);
    date <= end;
    date = shiftDate(date, 1)
  ) {
    const current = byDate.get(date);
    const previous = daily.filter(
      (row) =>
        row.date >= shiftDate(date, -28) &&
        row.date < date &&
        row.value != null &&
        (METRICS[key].group !== "wellness" ||
          (current?.scale != null && row.scale === current.scale)),
    );
    const values = previous.map((row) => row.value as number);
    const baseline = values.length >= 3 ? mean(values) : null;
    const sd =
      baseline == null
        ? null
        : Math.sqrt(
            values.reduce(
              (total, value) => total + (value - baseline) ** 2,
              0,
            ) / values.length,
          );
    result.push({
      date,
      value: current?.value ?? null,
      baseline,
      range:
        baseline == null || sd == null
          ? null
          : [Math.max(0, baseline - sd), baseline + sd],
      observations: values.length,
    });
  }
  return result;
}
export function workload(history: History, end: string, days: number) {
  const start = shiftDate(end, -(days - 1));
  const daily = dailyValues(history, "session_rpe");
  const values = daily.filter(
    (row) => row.date >= start && row.date <= end && row.value != null,
  );
  const previous = daily.filter(
    (row) =>
      row.date >= shiftDate(start, -days) &&
      row.date < start &&
      row.value != null,
  );
  const value = values.length
    ? values.reduce((sum, row) => sum + (row.value ?? 0), 0)
    : null;
  // Only compare complete windows; absent observations are not rest days.
  const baseline =
    values.length === days && previous.length === days
      ? previous.reduce((sum, row) => sum + (row.value ?? 0), 0)
      : null;
  return {
    value,
    baseline,
    change: percentChange(value, baseline),
    days: values.length,
  };
}
export function currentMetric(history: History, key: MetricKey, end: string) {
  const last = dailyValues(history, key)
    .filter((row) => row.date <= end)
    .at(-1);
  if (!last)
    return {
      value: null,
      baseline: null,
      delta: null,
      date: null,
      trend: null,
    };
  const point = series(history, key, last.date, "7").at(-1)!;
  const recent = dailyValues(history, key)
    .filter(
      (row) => row.date <= end && row.scale === last.scale && row.value != null,
    )
    .slice(-3);
  return {
    value: point.value,
    baseline: point.baseline,
    delta: difference(point.value, point.baseline),
    date: last.date,
    trend:
      recent.length === 3
        ? difference(recent.at(-1)!.value, recent[0].value)
        : null,
  };
}
export function roster(workspace: Workspace) {
  const end = workspaceDate(workspace);
  return workspace.overview.players.map((player) => {
    const history = workspace.history[player.player_id] ?? {
      metrics: [],
      wellness: [],
    };
    const alerts = workspace.alerts.filter(
      (a) => a.player_id === player.player_id,
    );
    return {
      ...player,
      history,
      alerts: sortAlerts(alerts),
      attention: attention(
        alerts,
        Boolean(
          player.wellness_date ||
          player.workload_date ||
          player.availability_date,
        ),
      ),
      load: workload(history, end, 7),
      fatigueMetric: currentMetric(history, "fatigue", end),
      wellnessMetric: currentMetric(history, "wellness_score", end),
      sorenessMetric: currentMetric(history, "muscle_soreness", end),
    };
  });
}
export type RosterPlayer = ReturnType<typeof roster>[number];
export function prioritize(players: RosterPlayer[]) {
  const rank = { high: 3, attention: 2, unknown: 1, normal: 0 };
  return [...players].sort(
    (a, b) =>
      rank[b.attention] - rank[a.attention] ||
      (a.review_priority ?? Infinity) - (b.review_priority ?? Infinity) ||
      b.active_alerts - a.active_alerts ||
      a.display_name.localeCompare(b.display_name),
  );
}
export type TimelineEvent = {
  id: string;
  date: string;
  title: string;
  detail: string;
  tone: "neutral" | "attention" | "high";
  kind: string;
};
export function events(history: PlayerHistory): TimelineEvent[] {
  const data: TimelineEvent[] = [
    ...history.metrics.map((row) => ({
      id: row.id,
      date: row.date,
      title: "Sesión registrada",
      detail: `${format(row.minutes)} min · ${format(row.session_rpe)} AU`,
      tone: "neutral" as const,
      kind: "session",
    })),
    ...[...history.alerts, ...(history.historicalAlerts ?? [])].map((row) => ({
      id: row.id,
      date: row.occurred_at.slice(0, 10),
      title: row.engine_mode
        ? "Cambio a revisar · demo"
        : "Alerta histórica de origen",
      detail: row.reason,
      tone:
        row.severity === "high" ? ("high" as const) : ("attention" as const),
      kind: "alert",
    })),
    ...history.injuries.map((row) => ({
      id: row.id,
      date: row.start_date,
      title: "Lesión registrada",
      detail:
        [row.body_area, row.injury_type].filter(Boolean).join(" · ") ||
        "Sin detalle",
      tone: "neutral" as const,
      kind: "injury",
    })),
  ];
  const availability = [...history.availability].sort((a, b) =>
    a.date.localeCompare(b.date),
  );
  availability.forEach((row, i) => {
    if (!i || row.status !== availability[i - 1].status)
      data.push({
        id: row.id,
        date: row.date,
        title: availabilityLabel[row.status],
        detail: row.notes ?? "Cambio de disponibilidad",
        tone: "neutral",
        kind: "availability",
      });
  });
  return data.sort((a, b) => b.date.localeCompare(a.date));
}
