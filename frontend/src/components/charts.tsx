"use client";
/**
 * Gráficos. Reglas: un solo eje Y por gráfico, valores del jugador en azul de marca,
 * lo "habitual" como banda gris neutra, leyenda siempre que hay 2+ series y tooltip.
 * Los colores semánticos (ámbar/rojo) se reservan para estados, no para series.
 */
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatDay, formatNumber, formatWeekday } from "@/lib/format";
import { historyChartData } from "@/lib/predictions";
import type { PredictionHistory, SeriesPoint, TeamTrendPoint } from "@/types";

const BLUE = "#017CBF";
const ORANGE = "#C2410C";
const BAR = "#8CCEEE";
const BAND = "#DDE5EE";
const GRID = "#E8EEF5";
const INK = "#64748B";

const axis = { fontSize: 12, fill: INK };
const tickDay = (value: string) => formatDay(value, false);

function ChartTooltip({
  active,
  payload,
  label,
  decimals = 0,
  unit = "",
}: {
  active?: boolean;
  payload?: {
    name: string;
    value: number | [number, number] | null;
    color: string;
  }[];
  label?: string;
  decimals?: number;
  unit?: string;
}) {
  if (!active || !payload?.length || !label) return null;
  return (
    <div className="chart-tooltip">
      <strong>{formatWeekday(label)}</strong>
      {payload.map((item) => (
        <span key={item.name}>
          <i style={{ background: item.color }} aria-hidden />
          {item.name}:{" "}
          <b>
            {Array.isArray(item.value)
              ? `${formatNumber(item.value[0], decimals)} – ${formatNumber(item.value[1], decimals)}`
              : formatNumber(item.value, decimals)}
            {unit}
          </b>
        </span>
      ))}
    </div>
  );
}

/** Tramos con episodio de molestias abierto, para sombrear el fondo del gráfico. */
function episodeSpans(points: SeriesPoint[]): [string, string][] {
  const spans: [string, string][] = [];
  let start: string | null = null;
  points.forEach((point, index) => {
    if (point.in_injury_episode && start === null) start = point.date;
    const last = index === points.length - 1;
    if (start !== null && (!point.in_injury_episode || last)) {
      spans.push([
        start,
        point.in_injury_episode ? point.date : points[index - 1].date,
      ]);
      start = null;
    }
  });
  return spans;
}

function Episodes({ points }: { points: SeriesPoint[] }) {
  return episodeSpans(points).map(([from, to]) => (
    <ReferenceArea
      key={from}
      x1={from}
      x2={to}
      fill="#AE3340"
      fillOpacity={0.08}
      strokeOpacity={0}
    />
  ));
}

function Frame({
  height = 280,
  children,
}: {
  height?: number;
  children: React.ReactElement;
}) {
  return (
    <div className="chart" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

/** Volumen de carga: barras diarias + media de 7 días y de 28 días (misma unidad). */
export function LoadChart({ points }: { points: SeriesPoint[] }) {
  return (
    <Frame height={320}>
      <ComposedChart
        data={points}
        margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
      >
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={tickDay}
          tick={axis}
          minTickGap={48}
          tickLine={false}
        />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={48} />
        <Tooltip content={<ChartTooltip unit=" UA" />} />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
        {Episodes({ points })}
        <Bar
          dataKey="daily_load"
          name="Carga del día"
          fill={BAR}
          radius={[3, 3, 0, 0]}
        />
        <Line
          dataKey="atl_7d"
          name="Media 7 días"
          stroke={BLUE}
          strokeWidth={2}
          dot={false}
          connectNulls
        />
        <Line
          dataKey="ctl_28d"
          name="Media 28 días"
          stroke={ORANGE}
          strokeWidth={2}
          dot={false}
          connectNulls
        />
      </ComposedChart>
    </Frame>
  );
}

type RangeDatum = {
  date: string;
  value: number | null;
  band: [number, number] | null;
};

/** Valor frente a su rango habitual (banda). Sirve para carga semanal y para bienestar. */
export function RangeChart({
  data,
  name,
  decimals = 1,
  domain,
  height = 220,
  dots = true,
  episodes,
  references = [],
}: {
  data: RangeDatum[];
  name: string;
  decimals?: number;
  domain?: [number, number];
  height?: number;
  dots?: boolean;
  episodes?: SeriesPoint[];
  /** Líneas horizontales de referencia del equipo (contexto, no umbral de riesgo). */
  references?: { value: number; label: string }[];
}) {
  return (
    <Frame height={height}>
      <ComposedChart
        data={data}
        margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
      >
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={tickDay}
          tick={axis}
          minTickGap={48}
          tickLine={false}
        />
        <YAxis
          tick={axis}
          tickLine={false}
          axisLine={false}
          width={48}
          domain={domain ?? ["auto", "auto"]}
          allowDecimals={false}
        />
        <Tooltip content={<ChartTooltip decimals={decimals} />} />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
        {episodes && Episodes({ points: episodes })}
        {references.map((ref) => (
          <ReferenceLine
            key={ref.label}
            y={ref.value}
            stroke={INK}
            strokeDasharray="5 4"
            strokeOpacity={0.7}
            ifOverflow="extendDomain"
            label={{
              value: ref.label,
              position: "insideTopRight",
              fontSize: 11,
              fill: INK,
            }}
          />
        ))}
        <Area
          dataKey="band"
          name="Rango habitual"
          fill={BAND}
          stroke="none"
          fillOpacity={0.9}
          connectNulls
          isAnimationActive={false}
        />
        <Line
          dataKey="value"
          name={name}
          stroke={BLUE}
          strokeWidth={2}
          dot={dots ? { r: 2.5, fill: BLUE, strokeWidth: 0 } : false}
          connectNulls={!dots}
          isAnimationActive={false}
        />
      </ComposedChart>
    </Frame>
  );
}

function weeklyLoadData(points: SeriesPoint[]): RangeDatum[] {
  return points.map((point) => ({
    date: point.date,
    value: point.load_7d.value ?? null,
    band:
      point.load_7d.low !== null &&
      point.load_7d.low !== undefined &&
      point.load_7d.high != null
        ? [point.load_7d.low, point.load_7d.high]
        : null,
  }));
}

function wellnessData(points: SeriesPoint[], metric: string): RangeDatum[] {
  return points.map((point) => {
    const item = point.wellness[metric];
    return {
      date: point.date,
      value: item?.value ?? null,
      band:
        item && item.low != null && item.high != null
          ? [item.low, item.high]
          : null,
    };
  });
}

/** Exposición (minutos) o intensidad (RPE): barras simples de un solo indicador. */
export function BarSeries({
  points,
  dataKey,
  name,
  decimals = 0,
  domain,
}: {
  points: SeriesPoint[];
  dataKey:
    "session_minutes" | "rpe_mean" | "total_distance_m" | "hsr_distance_m";
  name: string;
  decimals?: number;
  domain?: [number, number];
}) {
  return (
    <Frame height={200}>
      <ComposedChart
        data={points}
        margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
      >
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={tickDay}
          tick={axis}
          minTickGap={48}
          tickLine={false}
        />
        <YAxis
          tick={axis}
          tickLine={false}
          axisLine={false}
          width={48}
          domain={domain}
        />
        <Tooltip content={<ChartTooltip decimals={decimals} />} />
        <Bar dataKey={dataKey} name={name} fill={BLUE} radius={[3, 3, 0, 0]} />
      </ComposedChart>
    </Frame>
  );
}

/** Tendencia de equipo: una medida por gráfico (pequeños múltiplos, nunca doble eje). */
export function TeamTrend({
  points,
  dataKey,
  name,
  kind,
  decimals = 0,
  domain,
}: {
  points: TeamTrendPoint[];
  dataKey: "load_mean" | "readiness_mean" | "fatigue_mean" | "alerts";
  name: string;
  kind: "bar" | "line";
  decimals?: number;
  domain?: [number, number];
}) {
  return (
    <Frame height={190}>
      <ComposedChart
        data={points}
        margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
      >
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={tickDay}
          tick={axis}
          minTickGap={40}
          tickLine={false}
        />
        <YAxis
          tick={axis}
          tickLine={false}
          axisLine={false}
          width={44}
          domain={domain}
          allowDecimals={false}
        />
        <Tooltip content={<ChartTooltip decimals={decimals} />} />
        {kind === "bar" ? (
          <Bar dataKey={dataKey} name={name} fill={BAR} radius={[3, 3, 0, 0]} />
        ) : (
          <Line
            dataKey={dataKey}
            name={name}
            stroke={BLUE}
            strokeWidth={2}
            dot={{ r: 2.5, fill: BLUE, strokeWidth: 0 }}
            connectNulls
          />
        )}
      </ComposedChart>
    </Frame>
  );
}

export function WeeklyLoadChart({
  points,
  teamReference,
}: {
  points: SeriesPoint[];
  teamReference?: { p75: number; p90: number } | null;
}) {
  const references = teamReference
    ? [
        {
          value: teamReference.p75,
          label: `Zona alta del equipo · ${formatNumber(teamReference.p75, 0)}`,
        },
        {
          value: teamReference.p90,
          label: `Muy alta del equipo · ${formatNumber(teamReference.p90, 0)}`,
        },
      ]
    : [];
  return (
    <RangeChart
      references={references}
      data={weeklyLoadData(points)}
      name="Carga semanal (7 días)"
      decimals={0}
      dots={false}
      height={260}
      episodes={points}
    />
  );
}

export function WellnessChart({
  points,
  metric,
  name,
  domain,
}: {
  points: SeriesPoint[];
  metric: string;
  name: string;
  domain?: [number, number];
}) {
  return (
    <RangeChart
      data={wellnessData(points, metric)}
      name={name}
      domain={domain}
      episodes={points}
    />
  );
}

/**
 * Histórico de predicción (solo salidas fuera de muestra). Línea azul = estimación del
 * modelo (percentil). Los eventos reales NO son una serie: se marcan con un triángulo rojo
 * pegado al eje inferior, en el día de la predicción cuyo día siguiente tuvo el evento.
 */
function EventMarker({ cx, cy }: { cx?: number; cy?: number }) {
  if (cx == null || cy == null) return null;
  return (
    <path
      d={`M ${cx} ${cy - 6} L ${cx + 5} ${cy + 3} L ${cx - 5} ${cy + 3} Z`}
      fill="#AE3340"
    />
  );
}

export function PredictionHistoryChart({
  history,
}: {
  history: PredictionHistory;
}) {
  const data = historyChartData(history);
  return (
    <Frame height={240}>
      <ComposedChart
        data={data}
        margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
      >
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={tickDay}
          tick={axis}
          minTickGap={48}
          tickLine={false}
        />
        <YAxis
          tick={axis}
          tickLine={false}
          axisLine={false}
          width={40}
          domain={[0, 100]}
        />
        <Tooltip content={<ChartTooltip />} />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
        <ReferenceLine
          y={90}
          stroke={INK}
          strokeDasharray="5 4"
          strokeOpacity={0.6}
          label={{
            value: "Atención (top 10 %)",
            position: "insideTopRight",
            fontSize: 11,
            fill: INK,
          }}
        />
        <Line
          dataKey="percentile"
          name="Estimación del modelo (percentil)"
          stroke={BLUE}
          strokeWidth={1.8}
          dot={false}
          connectNulls
          isAnimationActive={false}
        />
        <Scatter
          dataKey="event"
          name="Al día siguiente ocurrió el evento"
          fill="#AE3340"
          shape={<EventMarker />}
          legendType="triangle"
          isAnimationActive={false}
        />
      </ComposedChart>
    </Frame>
  );
}
