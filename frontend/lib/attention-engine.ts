import {
  dailyValues,
  format,
  mean,
  percentChange,
  shiftDate,
  METRICS,
  type History,
  type MetricKey,
} from "./monitoring.ts";
import type { Alert, AttentionSignal, Player } from "../types/index";

/** Statistical demonstration only. Never enabled for club/open-science sources. */
export const DEMO_RULES = {
  version: "demo-statistical-v1",
  windowDays: 28,
  minimumDays: 7,
  standardDeviations: 1.5,
  metrics: [
    "session_rpe",
    "fatigue",
    "wellness_score",
    "sleep_quality",
    "recovery",
  ] as MetricKey[],
};
export type SignalRules = typeof DEMO_RULES;

export type DerivedMetric = Omit<AttentionSignal, "explanation" | "zScore"> & {
  zScore: number | null;
};
export function deriveFeatures(
  history: History,
  date: string,
  rules: SignalRules = DEMO_RULES,
): DerivedMetric[] {
  if (
    !Number.isInteger(rules.windowDays) ||
    rules.windowDays < 1 ||
    !Number.isInteger(rules.minimumDays) ||
    rules.minimumDays < 3 ||
    rules.minimumDays > rules.windowDays ||
    !Number.isFinite(rules.standardDeviations) ||
    rules.standardDeviations <= 0
  )
    throw new Error("Configuración estadística no válida.");
  return rules.metrics.flatMap((metric) => {
    const daily = dailyValues(history, metric);
    const current = daily.find((row) => row.date === date);
    if (current?.value == null) return [];
    const previous = daily.filter(
      (row) =>
        row.date >= shiftDate(date, -rules.windowDays) &&
        row.date < date &&
        row.value != null &&
        row.scale === current.scale,
    );
    if (previous.length < rules.minimumDays) return [];
    const values = previous.map((row) => row.value!);
    const baseline = mean(values)!;
    const sd = Math.sqrt(
      values.reduce((sum, value) => sum + (value - baseline) ** 2, 0) /
        values.length,
    );
    // A constant reference cannot define a meaningful standardized deviation.
    const delta = current.value - baseline;
    const zScore = sd === 0 ? null : delta / sd;
    const recent = previous.slice(-2);
    return [
      {
        metric,
        label: METRICS[metric].label,
        unit: METRICS[metric].unit,
        date,
        current: current.value,
        baseline,
        delta,
        percentChange: percentChange(current.value, baseline),
        zScore,
        trend: recent.length === 2 ? current.value - recent[0].value! : null,
        sampleDays: values.length,
        from: shiftDate(date, -rules.windowDays),
        through: shiftDate(date, -1),
        scale: current.scale ?? null,
      },
    ];
  });
}

export function deriveSignals(
  history: History,
  date: string,
  rules: SignalRules = DEMO_RULES,
): AttentionSignal[] {
  return deriveFeatures(history, date, rules).flatMap((feature) =>
    feature.zScore != null &&
    Math.abs(feature.zScore) >= rules.standardDeviations
      ? [
          {
            ...feature,
            zScore: feature.zScore,
            explanation: `El registro de ${feature.label.toLowerCase()} del ${date} está ${feature.percentChange == null ? "" : `un ${format(Math.abs(feature.percentChange))}% `}${feature.delta > 0 ? "por encima" : "por debajo"} de su media de las últimas cuatro semanas (${format(feature.baseline)} ${feature.unit}).`,
          },
        ]
      : [],
  );
}

export function demoAlerts(
  player: Player,
  history: History,
  end: string,
  enabled: boolean,
  rules: SignalRules = DEMO_RULES,
): Alert[] {
  if (!enabled) return [];
  const dates = [
    ...new Set(
      [...history.metrics, ...history.wellness].map((row) => row.date),
    ),
  ]
    .filter((date) => date <= end)
    .sort();
  return dates.flatMap((date) => {
    const signals = deriveSignals(history, date, rules);
    if (!signals.length) return [];
    const first = signals[0];
    return [
      {
        id: `demo-${player.id}-${date}-${rules.version}`,
        source_id: player.source_id,
        player_id: player.id,
        created_at: `${date}T12:00:00Z`,
        updated_at: `${date}T12:00:00Z`,
        occurred_at: `${date}T12:00:00Z`,
        alert_type: "statistical_demo",
        severity: "low" as const,
        metric: signals.map((signal) => signal.label).join(" · "),
        current_value: first.current,
        baseline_value: first.baseline,
        deviation: first.delta,
        reason: `${signals.length} ${signals.length === 1 ? "cambio que conviene revisar" : "cambios que conviene revisar"} respecto a los registros habituales del jugador.`,
        status: "pending" as const,
        rule_version: rules.version,
        signals,
        engine_mode: "demo" as const,
      },
    ];
  });
}
