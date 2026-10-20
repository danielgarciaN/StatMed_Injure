"use client";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { dateLabel, format, type SeriesPoint } from "@/lib/monitoring";
import { weeklyDisplay } from "@/lib/chart-periods";
import { EmptyState } from "./monitoring-ui";
export type ComparisonSeries = {
  label: string;
  data: SeriesPoint[];
  color: string;
};
type ChartPoint = SeriesPoint & {
  from?: string;
  days?: number;
  observed?: number;
  comparisons?: {
    label: string;
    value: number | null;
    baseline: number | null;
  }[];
};

function ChartTooltip({
  active,
  payload,
  unit,
}: {
  active?: boolean;
  payload?: readonly { payload?: ChartPoint }[];
  unit: string;
}) {
  const point = payload?.[0]?.payload;
  if (!active || !point) return null;
  const difference =
    point.value != null && point.baseline != null
      ? point.value - point.baseline
      : null;
  return (
    <div className="chart-tooltip">
      <strong>
        {point.from ? `${dateLabel(point.from)} — ` : ""}
        {dateLabel(point.date)} · {point.date.slice(0, 4)}
      </strong>
      {point.days && (
        <p>
          Media diaria · {point.observed}/{point.days} días registrados
        </p>
      )}
      <dl>
        <div>
          <dt>Valor actual</dt>
          <dd>
            {format(point.value)} {point.value != null ? unit : ""}
          </dd>
        </div>
        <div>
          <dt>Valor habitual</dt>
          <dd>
            {format(point.baseline)} {point.baseline != null ? unit : ""}
          </dd>
        </div>
        <div>
          <dt>Diferencia</dt>
          <dd>
            {difference == null
              ? "Sin comparación"
              : `${difference > 0 ? "+" : ""}${format(difference)} ${unit}`}
          </dd>
        </div>
      </dl>
      {point.comparisons?.map((item) => (
        <div className="tooltip-comparison" key={item.label}>
          <strong>{item.label}</strong>
          <span>
            {format(item.value)} {unit}
          </span>
          <small>
            Valor habitual: {format(item.baseline)} · Diferencia:{" "}
            {item.value != null && item.baseline != null
              ? format(item.value - item.baseline)
              : "—"}
          </small>
        </div>
      ))}
    </div>
  );
}

export function TimeSeriesChart({
  data,
  label,
  unit = "",
  markers = [],
  selectedDate,
  comparisons = [],
  description = "Referencia de las últimas 4 semanas, cuando hay al menos 3 días registrados. La franja muestra su rango habitual. Los huecos indican días sin datos.",
}: {
  data: SeriesPoint[];
  label: string;
  unit?: string;
  markers?: { date: string; high: boolean }[];
  selectedDate?: string | null;
  comparisons?: ComparisonSeries[];
  description?: string;
}) {
  const indices = comparisons.map(
    (item) => new Map(item.data.map((point) => [point.date, point])),
  );
  const chartData = data.map((point) => ({
    ...point,
    ...Object.fromEntries(
      comparisons.map((_, i) => [
        `comparison${i}`,
        indices[i].get(point.date)?.value ?? null,
      ]),
    ),
    comparisons: comparisons.map((item, i) => ({
      label: item.label,
      value: indices[i].get(point.date)?.value ?? null,
      baseline: indices[i].get(point.date)?.baseline ?? null,
    })),
  }));
  const weekly = data.length > 60;
  const displayed = weekly ? weeklyDisplay(data) : data;
  const comparisonWeeks = comparisons.map(
    (item) => new Map(weeklyDisplay(item.data).map((p) => [p.date, p])),
  );
  const displayedData = weekly
    ? displayed.map((point) => ({
        ...point,
        ...Object.fromEntries(
          comparisons.map((_, i) => [
            `comparison${i}`,
            comparisonWeeks[i].get(point.date)?.value ?? null,
          ]),
        ),
        comparisons: comparisons.map((item, i) => ({
          label: item.label,
          value: comparisonWeeks[i].get(point.date)?.value ?? null,
          baseline: comparisonWeeks[i].get(point.date)?.baseline ?? null,
        })),
      }))
    : chartData;
  if (!data.some((point) => point.value != null))
    return (
      <EmptyState detail={`No hay registros de ${label.toLowerCase()}.`} />
    );
  return (
    <div className="time-series">
      {weekly && (
        <p className="small">
          Vista semanal · media diaria de cada semana. Las semanas con días sin
          datos quedan vacías. El detalle diario se conserva en la tabla.
        </p>
      )}
      <div className="chart-legend">
        <span>
          <i className="legend-line blue" />
          {label}
        </span>
        {comparisons.map((item) => (
          <span key={item.label}>
            <i className="legend-line" style={{ borderColor: item.color }} />
            {item.label}
          </span>
        ))}
        {data.some((point) => point.baseline != null) && (
          <span>
            <i className="legend-line grey" />
            Valor habitual
          </span>
        )}
        {data.some((point) => point.range != null) && (
          <span>
            <i className="legend-band" />
            Rango habitual
          </span>
        )}
        {markers.some((marker) =>
          data.some((point) => point.date === marker.date),
        ) && (
          <span>
            <i className="legend-event" />
            Alerta registrada
          </span>
        )}
      </div>
      <div
        className="chart-canvas"
        key={`${label}-${data[0]?.date}-${data.at(-1)?.date}`}
        role="group"
        aria-label={`Evolución de ${label}; ${data.filter((p) => p.value != null).length} días con datos. Tabla de valores disponible debajo.`}
      >
        <ResponsiveContainer
          width="100%"
          height="100%"
          minWidth={0}
          initialDimension={{ width: 700, height: 400 }}
        >
          <ComposedChart
            data={displayedData}
            margin={{ top: 20, right: 16, left: 0, bottom: 8 }}
            accessibilityLayer
          >
            <CartesianGrid
              strokeDasharray="3 5"
              vertical={false}
              stroke="#e5eaf1"
            />
            <XAxis
              dataKey="date"
              tickFormatter={dateLabel}
              minTickGap={40}
              tick={{ fontSize: 12, fill: "#627188" }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              width={48}
              tick={{ fontSize: 12, fill: "#627188" }}
              tickFormatter={format}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              content={<ChartTooltip unit={unit} />}
              cursor={{
                stroke: "#7da4d8",
                strokeWidth: 1,
                strokeDasharray: "4 4",
              }}
              isAnimationActive={false}
            />
            <Area
              dataKey="range"
              name="Rango habitual"
              stroke="none"
              fill="#d9effa"
              fillOpacity={0.65}
              isAnimationActive={false}
              connectNulls={false}
            />
            <Line
              dataKey="baseline"
              name="Valor habitual"
              type="linear"
              stroke="#94a3b8"
              strokeDasharray="5 4"
              dot={false}
              strokeWidth={1.5}
              isAnimationActive={false}
              connectNulls={false}
            />
            <Line
              dataKey="value"
              name={label}
              type="linear"
              stroke="#017cbf"
              strokeWidth={3}
              dot={
                data.length <= 28
                  ? { r: 2, fill: "#017cbf", strokeWidth: 0 }
                  : false
              }
              activeDot={{ r: 6, stroke: "white", strokeWidth: 3 }}
              isAnimationActive={false}
              connectNulls={false}
            />
            {comparisons.map((item, i) => (
              <Line
                key={item.label}
                dataKey={`comparison${i}`}
                name={item.label}
                stroke={item.color}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
                connectNulls={false}
              />
            ))}
            {(weekly ? [] : markers)
              .filter((marker) =>
                data.some((point) => point.date === marker.date),
              )
              .map((marker) => (
                <ReferenceLine
                  key={marker.date}
                  x={marker.date}
                  stroke={marker.high ? "#bf4149" : "#bb820e"}
                  strokeDasharray="3 4"
                  label={{
                    value: "Alerta",
                    fill: marker.high ? "#a32a34" : "#946511",
                    fontSize: 10,
                    position: "insideTopRight",
                  }}
                />
              ))}
            {(weekly ? [] : markers).map((marker) => {
              const point = data.find((item) => item.date === marker.date);
              return point?.value != null ? (
                <ReferenceDot
                  key={`dot-${marker.date}`}
                  x={marker.date}
                  y={point.value}
                  r={5}
                  fill={marker.high ? "#b73948" : "#b27a12"}
                  stroke="white"
                  strokeWidth={2}
                />
              ) : null;
            })}
            {selectedDate && !weekly && (
              <ReferenceLine
                x={selectedDate}
                stroke="#152e51"
                strokeWidth={2}
                label={{
                  value: "Evento",
                  fontSize: 12,
                  position: "insideBottomRight",
                }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="chart-description">{description}</p>
      <details className="chart-data">
        <summary>Ver datos del gráfico</summary>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Datos de {label}</caption>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>
                  {label} {unit}
                </th>
                <th>Valor habitual</th>
                <th>Días de referencia</th>
                {comparisons.map((item) => (
                  <th key={item.label}>{item.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {chartData.map((point) => (
                <tr key={point.date}>
                  <td>{dateLabel(point.date)}</td>
                  <td>{format(point.value)}</td>
                  <td>{format(point.baseline)}</td>
                  <td>{point.observations}</td>
                  {point.comparisons.map((item) => (
                    <td key={item.label}>{format(item.value)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
