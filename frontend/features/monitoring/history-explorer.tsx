"use client";
import { useState } from "react";
import {
  EmptyState,
  EventTimeline,
  MetricSelector,
  SectionHeading,
} from "@/components/monitoring-ui";
import { TimeSeriesChart } from "@/components/time-series-chart";
import {
  currentMetric,
  dateLabel,
  events,
  format,
  METRICS,
  periodStart,
  scaleLabel,
  series,
  signed,
  type MetricKey,
  type Period,
  type PlayerHistory,
} from "@/lib/monitoring";

export function HistoryExplorer({
  history,
  end,
  period,
}: {
  history: PlayerHistory;
  end: string;
  period: Period;
}) {
  const [metric, setMetric] = useState<MetricKey>("session_rpe");
  const [eventType, setEventType] = useState("all");
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const points = series(history, metric, end, period);
  const start = periodStart(end, period);
  const timeline = events(history).filter(
    (event) =>
      event.date >= start &&
      event.date <= end &&
      (eventType === "all" || event.kind === eventType),
  );
  const current = currentMetric(history, metric, end);
  const markers = [
    ...new Set(history.alerts.map((a) => a.occurred_at.slice(0, 10))),
  ].map((date) => ({
    date,
    high: history.alerts.some(
      (a) => a.occurred_at.startsWith(date) && a.severity === "high",
    ),
  }));
  return (
    <section className="history-explorer">
      <div className="panel">
        <SectionHeading
          title="Evolución temporal"
          subtitle={`${dateLabel(start)} — ${dateLabel(end)} · ${METRICS[metric].help}`}
        >
          <MetricSelector value={metric} onChange={setMetric} />
        </SectionHeading>
        <div className="chart-summary">
          <strong>
            {format(current.value)} <small>{METRICS[metric].unit}</small>
          </strong>
          <span>
            Valor habitual <b>{format(current.baseline)}</b>
          </span>
          <span>
            Cambio <b>{signed(current.delta)}</b>
          </span>
          <span className="muted">
            {METRICS[metric].group === "wellness"
              ? scaleLabel(history.wellness)
              : "Valores diarios registrados"}
          </span>
        </div>
        <TimeSeriesChart
          data={points}
          label={METRICS[metric].label}
          unit={METRICS[metric].unit}
          markers={markers}
          selectedDate={selectedDate}
        />
        <p className="footnote">
          Las marcas de alerta indican coincidencia temporal, no atribuyen la
          alerta a esta variable.
        </p>
      </div>
      <section className="panel events-panel">
        <SectionHeading
          title="Eventos"
          subtitle="Selecciona un evento para situarlo en el gráfico."
        >
          <label className="field-label">
            Tipo de evento
            <select
              aria-label="Tipo de evento"
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
            >
              <option value="all">Todos</option>
              <option value="alert">Alertas</option>
              <option value="session">Sesiones</option>
              <option value="availability">Disponibilidad</option>
              <option value="injury">Lesiones</option>
            </select>
          </label>
        </SectionHeading>
        <EventTimeline
          events={timeline}
          selectedDate={selectedDate}
          onSelect={(date) =>
            setSelectedDate(selectedDate === date ? null : date)
          }
        />
        <p className="footnote">
          Tipos de sesión y tests físicos no disponibles en esta fuente.
        </p>
      </section>
      {!history.metrics.length && !history.wellness.length && (
        <EmptyState title="Aún no hay histórico para este jugador." />
      )}
    </section>
  );
}
