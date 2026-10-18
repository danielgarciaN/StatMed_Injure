"use client";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { dateLabel, format, type SeriesPoint } from "@/lib/monitoring";
import { EmptyState } from "./monitoring-ui";

export function TimeSeriesChart({
  data,
  label,
  unit = "",
  markers = [],
  selectedDate,
  description = "Media de los 28 días anteriores (mínimo 3 días con registro). Banda descriptiva: ±1 desviación estándar. Los huecos son datos ausentes.",
}: {
  data: SeriesPoint[];
  label: string;
  unit?: string;
  markers?: { date: string; high: boolean }[];
  selectedDate?: string | null;
  description?: string;
}) {
  if (!data.some((point) => point.value != null))
    return (
      <EmptyState detail={`No hay registros de ${label.toLowerCase()}.`} />
    );
  return (
    <div className="time-series">
      <div className="chart-legend">
        <span>
          <i className="legend-line blue" />
          {label}
        </span>
        {data.some((point) => point.baseline != null) && (
          <span>
            <i className="legend-line grey" />
            Baseline
          </span>
        )}
        {data.some((point) => point.range != null) && (
          <span>
            <i className="legend-band" />
            Variación histórica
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
        role="group"
        aria-label={`Evolución de ${label}; ${data.filter((p) => p.value != null).length} días con datos. Tabla de valores disponible debajo.`}
      >
        <ResponsiveContainer
          width="100%"
          height="100%"
          minWidth={0}
          initialDimension={{ width: 700, height: 280 }}
        >
          <ComposedChart
            data={data}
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
              tick={{ fontSize: 11, fill: "#627188" }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              width={48}
              tick={{ fontSize: 11, fill: "#627188" }}
              tickFormatter={format}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              labelFormatter={(value) => dateLabel(String(value))}
              formatter={(value, name) => [
                Array.isArray(value)
                  ? value.map((v) => format(Number(v))).join(" – ")
                  : `${format(Number(value))} ${unit}`,
                name,
              ]}
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #dbe3ee",
                fontSize: 12,
              }}
            />
            <Area
              dataKey="range"
              name="Variación histórica"
              stroke="none"
              fill="#e8edf3"
              isAnimationActive={false}
              connectNulls={false}
            />
            <Line
              dataKey="baseline"
              name="Baseline"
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
              stroke="#2463dc"
              strokeWidth={2.5}
              dot={
                data.length <= 28
                  ? { r: 2, fill: "#2463dc", strokeWidth: 0 }
                  : false
              }
              activeDot={{ r: 5 }}
              isAnimationActive={false}
              connectNulls={false}
            />
            {markers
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
            {selectedDate && (
              <ReferenceLine
                x={selectedDate}
                stroke="#152e51"
                strokeWidth={2}
                label={{
                  value: "Evento",
                  fontSize: 11,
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
                <th>Baseline</th>
                <th>Días de referencia</th>
              </tr>
            </thead>
            <tbody>
              {data.map((point) => (
                <tr key={point.date}>
                  <td>{dateLabel(point.date)}</td>
                  <td>{format(point.value)}</td>
                  <td>{format(point.baseline)}</td>
                  <td>{point.observations}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
