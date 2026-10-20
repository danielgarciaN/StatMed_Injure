"use client";
import { useState } from "react";
import {
  AttentionBadge,
  MetricHelp,
  EmptyState,
  EventTimeline,
  PlayerAvatar,
  SectionHeading,
  StatusBadge,
} from "@/components/monitoring-ui";
import { useSelectedTeam } from "@/components/team-context";
import { TimeSeriesChart } from "@/components/time-series-chart";
import {
  attention,
  availabilityLabel,
  currentMetric,
  dailyValues,
  events,
  format,
  METRICS,
  percentChange,
  periodStart,
  scaleLabel,
  series,
  signed,
  workload,
  type MetricKey,
  type Period,
  type PlayerHistory,
} from "@/lib/monitoring";
import {
  loadEvolution,
  rollingLoad,
  physicalTestSeries,
} from "@/lib/analysis-data";
import type { AnalysisExtras, Player, PhysicalTest } from "@/types";
import { AlertTable } from "./alerts";

type SectionProps = {
  history: PlayerHistory;
  end: string;
  period: Period;
  extras?: AnalysisExtras;
};
const exposureKeys: MetricKey[] = [
  "minutes",
  "total_distance",
  "high_speed_distance",
  "sprint_distance",
];
const intensityKeys: MetricKey[] = [
  "rpe",
  "session_rpe",
  "distance_per_minute",
  "mean_speed",
  "max_speed",
];
const wellnessKeys: MetricKey[] = [
  "fatigue",
  "muscle_soreness",
  "readiness",
  "sleep_quality",
  "stress",
  "mood",
  "recovery",
  "wellness_score",
];

export function PlayerHeader({
  player,
  history,
  end,
  period,
}: SectionProps & { player: Player }) {
  const team = useSelectedTeam();
  const status = [...history.availability]
    .filter((row) => row.date <= end)
    .sort((a, b) => a.date.localeCompare(b.date))
    .at(-1);
  const review = (history.historicalAlerts ?? [])
    .map((alert) => alert.reviewed_at)
    .filter((value): value is string => Boolean(value))
    .sort()
    .at(-1);
  const last = [...history.metrics]
    .filter((row) => row.date <= end)
    .sort((a, b) => a.date.localeCompare(b.date))
    .at(-1);
  const pending = history.alerts.filter(
    (alert) =>
      alert.status === "pending" && alert.occurred_at.slice(0, 10) <= end,
  );
  const signalCount = pending.reduce(
    (sum, alert) => sum + (alert.signals?.length ?? 0),
    0,
  );
  return (
    <section className="longitudinal-player-header">
      <div className="profile-identity">
        <PlayerAvatar
          name={player.display_name}
          photo={player.photo_url}
          large
        />
        <div>
          <p className="eyebrow">
            {team?.name ?? "Plantilla"} ·{" "}
            {player.position ?? "Posición no disponible"}
          </p>
          <h2>{player.display_name}</h2>
          <StatusBadge status={status?.status} />
          <p className="muted">
            {periodStart(end, period)} — {end}
          </p>
        </div>
      </div>
      <div className="player-header-context">
        <p className="eyebrow">NIVEL DE ATENCIÓN</p>
        <AttentionBadge
          level={attention(
            pending,
            Boolean(history.metrics.length || history.wellness.length),
          )}
        />
        <p>
          {signalCount
            ? `${signalCount} cambios pendientes de revisión en el histórico`
            : "Sin cambios pendientes de revisión"}
        </p>
        <dl>
          <div>
            <dt>Última sesión</dt>
            <dd>{last?.date ?? "Sin registro"}</dd>
          </div>
          <div>
            <dt>Última revisión</dt>
            <dd>{review?.slice(0, 10) ?? "Sin registro"}</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}

function MetricMatrix({
  history,
  end,
  keys,
}: {
  history: PlayerHistory;
  end: string;
  keys: MetricKey[];
}) {
  return (
    <div className="metric-matrix">
      {keys.map((key) => {
        const current = currentMetric(history, key, end);
        return (
          <article key={key}>
            <span className="metric-label">
              {METRICS[key].label} <MetricHelp metric={key} />
            </span>
            <strong>
              {format(current.value)}{" "}
              <small>{current.value != null ? METRICS[key].unit : ""}</small>
            </strong>
            <p>
              Valor habitual <b>{format(current.baseline)}</b>
            </p>
            <p>
              Cambio <b>{signed(current.delta)}</b> · Tendencia{" "}
              <b>
                {current.trend == null
                  ? "—"
                  : `${current.trend > 0 ? "↑" : current.trend < 0 ? "↓" : "→"} ${signed(current.trend)}`}
              </b>{" "}
              · 3 registros
            </p>
            <small>{current.date ?? "Sin datos de origen"}</small>
          </article>
        );
      })}
    </div>
  );
}
function MetricChart({
  title,
  keys,
  history,
  end,
  period,
  combine = false,
}: SectionProps & { title: string; keys: MetricKey[]; combine?: boolean }) {
  const [key, setKey] = useState<MetricKey>(
    () =>
      keys.find((candidate) =>
        dailyValues(history, candidate).some(
          (point) => point.date <= end && point.value != null,
        ),
      ) ?? keys[0],
  );
  const mixed =
    combine &&
    new Set(
      history.wellness
        .filter((row) => row.date <= end)
        .map((row) => row.scale_name ?? ""),
    ).size > 1;
  const otherKeys =
    combine && !mixed ? keys.filter((item) => item !== key) : [];
  return (
    <section className="analytic-chart">
      <SectionHeading
        title={title}
        subtitle={
          combine
            ? "La referencia y el rango habitual corresponden a la variable seleccionada. Consulta la escala de cada cuestionario."
            : METRICS[key].help
        }
      />
      <div
        className="chart-controls"
        role="group"
        aria-label={`Variable de ${title}`}
      >
        {keys.map((item) => (
          <button
            type="button"
            className={item === key ? "selected" : ""}
            aria-pressed={item === key}
            onClick={() => setKey(item)}
            key={item}
          >
            {METRICS[item].label}
          </button>
        ))}
      </div>
      {mixed && (
        <p className="footnote">
          Escalas mixtas: se presenta una variable cada vez para evitar
          superponer cuestionarios incompatibles.
        </p>
      )}
      <TimeSeriesChart
        label={METRICS[key].label}
        unit={METRICS[key].unit}
        data={series(history, key, end, period)}
        comparisons={otherKeys.map((item, index) => ({
          label: METRICS[item].label,
          color: ["#055681", "#64748b"][index],
          data: series(history, item, end, period),
        }))}
        markers={history.alerts
          .filter((alert) =>
            alert.signals?.some((signal) => signal.metric === key),
          )
          .map((alert) => ({
            date: alert.occurred_at.slice(0, 10),
            high: false,
          }))}
      />
    </section>
  );
}

export function LoadExposureSection(props: SectionProps) {
  const { history, end, period } = props;
  const load = loadEvolution(history, end, period);
  const weekly = workload(history, end, 7);
  const kpis = [
    {
      label: "Carga diaria (AU)",
      value: load.daily.at(-1)?.value ?? null,
      unit: "AU",
      note: "Suma diaria de duración × RPE",
    },
    {
      label: "Carga últimos 7 días",
      value: weekly.value,
      unit: "AU",
      note: `${weekly.days}/7 días observados · 7d previos: ${format(weekly.baseline)} AU`,
    },
    ...[7, 28, 42].map((days) => ({
      label: `Media últimos ${days} días`,
      value: rollingLoad(history, end, days).value,
      unit: "AU/día",
      note: `Registros disponibles · ${rollingLoad(history, end, days).observedDays}/${days} días observados`,
    })),
  ];
  return (
    <section id="load" className="longitudinal-section">
      <SectionHeading
        title="Carga y exposición"
        subtitle="01 / Volumen, acumulación e intensidad. El dato ausente nunca equivale a descanso."
      />
      <div className="load-kpis">
        {kpis.map((item) => (
          <article key={item.label}>
            <span className="metric-label">
              {item.label} <MetricHelp metric="session_rpe" />
            </span>
            <strong>
              {format(item.value)}{" "}
              <small>{item.value != null ? item.unit : ""}</small>
            </strong>
            <p>{item.note}</p>
          </article>
        ))}
      </div>
      <p className="footnote">
        Las medias requieren registros de todos los días de la ventana. Un día
        sin datos no se considera descanso.
      </p>
      <section className="analytic-chart">
        <SectionHeading
          title="Evolución de carga"
          subtitle="Carga diaria y medias móviles de 7 y 28 días, incluyendo el día actual. Valor habitual: días anteriores."
        />
        <TimeSeriesChart
          data={load.daily}
          label="Carga diaria"
          unit="AU"
          comparisons={[
            {
              label: "Media últimos 7 días",
              color: "#055681",
              data: load.rolling7,
            },
            {
              label: "Media últimas 4 semanas",
              color: "#64748b",
              data: load.rolling28,
            },
          ]}
        />
      </section>
      <MetricMatrix
        history={history}
        end={end}
        keys={["minutes", "total_distance", "rpe", "distance_per_minute"]}
      />
      <MetricChart {...props} title="Exposición" keys={exposureKeys} />
      <MetricChart {...props} title="Intensidad" keys={intensityKeys} />
    </section>
  );
}
export function WellnessRecoverySection(props: SectionProps) {
  return (
    <section id="wellness" className="longitudinal-section">
      <SectionHeading
        title="Bienestar y recuperación"
        subtitle={`02 / Respuesta subjetiva · ${scaleLabel(props.history.wellness)}. Tendencia: diferencia entre la primera y última de tres observaciones.`}
      />
      <MetricMatrix
        history={props.history}
        end={props.end}
        keys={wellnessKeys}
      />
      <MetricChart
        {...props}
        title="Fatiga, molestias y disposición"
        keys={["fatigue", "muscle_soreness", "readiness"]}
        combine
      />
      <MetricChart
        {...props}
        title="Sueño, estrés y ánimo"
        keys={["sleep_quality", "stress", "mood"]}
        combine
      />
      <MetricChart
        {...props}
        title="Bienestar y recuperación"
        keys={["wellness_score", "recovery"]}
        combine
      />
    </section>
  );
}

function TestResults({
  tests,
  end,
  period,
}: {
  tests: PhysicalTest[];
  end: string;
  period: Period;
}) {
  const groups = Map.groupBy(
    tests.filter((row) => row.date <= end),
    (row) =>
      `${row.metric}|${row.protocol}|${row.unit}|${row.side ?? "bilateral"}`,
  );
  return (
    <>
      {" "}
      <div className="table-scroll">
        <table>
          <caption className="sr-only">Resultados de tests físicos</caption>
          <thead>
            <tr>
              {[
                "Test / protocolo",
                "Lado",
                "Último",
                "Anterior",
                "Valor habitual 28d",
                "Cambio",
              ].map((label) => (
                <th key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[...groups].map(([key, values]) => {
              const sorted = [...values].sort(
                (a, b) =>
                  a.date.localeCompare(b.date) ||
                  a.recorded_at.localeCompare(b.recorded_at),
              );
              const last = sorted.at(-1)!;
              const points = physicalTestSeries(values, last.date, "7");
              const baseline = points.at(-1)?.baseline ?? null;
              return (
                <tr key={key}>
                  <td>
                    {last.metric}
                    <span className="cell-note">{last.protocol}</span>
                  </td>
                  <td>{last.side ?? "No especificado"}</td>
                  <td>
                    {format(last.value)} {last.unit}
                    <span className="cell-note">{last.date}</span>
                  </td>
                  <td>
                    {format(
                      sorted.filter((item) => item.date < last.date).at(-1)
                        ?.value,
                    )}
                  </td>
                  <td>{format(baseline)}</td>
                  <td>{signed(percentChange(last.value, baseline))} %</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {[...groups].map(([key, values]) => {
        const points = physicalTestSeries(values, end, period);
        if (points.filter((point) => point.value != null).length < 3)
          return null;
        const test = values[0];
        return (
          <section className="analytic-chart" key={key}>
            <SectionHeading
              title={test.metric}
              subtitle={`${test.protocol} · ${test.side === "left" ? "Izquierdo" : test.side === "right" ? "Derecho" : test.side === "bilateral" ? "Bilateral" : "Lado no especificado"}`}
            />
            <TimeSeriesChart
              data={points}
              label={test.metric}
              unit={test.unit}
            />
          </section>
        );
      })}
    </>
  );
}
export function PhysicalPerformanceSection(props: SectionProps) {
  const tests = props.extras?.physicalTests ?? [];
  const availableKeys = (
    ["max_speed", "sprint_distance", "high_speed_distance"] as MetricKey[]
  ).filter(
    (key) =>
      dailyValues(props.history, key).filter(
        (row) => row.date <= props.end && row.value != null,
      ).length >= 2,
  );
  return (
    <section id="performance" className="longitudinal-section">
      <SectionHeading
        title="Rendimiento físico"
        subtitle="03 / Capacidad y resultados por protocolo. Las asimetrías describen diferencias; no determinan riesgo."
      />
      {tests.length ? (
        <TestResults tests={tests} end={props.end} period={props.period} />
      ) : (
        <EmptyState
          title="No hay tests físicos registrados."
          detail="CMJ, fuerza, movilidad y asimetrías aparecerán con sus protocolos, unidades y lateralidad."
        />
      )}
      {availableKeys.length ? (
        <MetricChart
          {...props}
          title="Rendimiento registrado en sesión"
          keys={availableKeys}
        />
      ) : (
        <p className="footnote">
          Sin histórico suficiente de velocidad máxima, sprint o HSR. Los datos
          de sesión no sustituyen un test físico.
        </p>
      )}
    </section>
  );
}

export function AvailabilityIncidentsSection({
  history,
  end,
  period,
  extras,
}: SectionProps) {
  const status = [...history.availability]
    .filter((row) => row.date <= end)
    .sort((a, b) => a.date.localeCompare(b.date))
    .at(-1);
  const stages = [
    ["treatment", "Tratamiento"],
    ["rehab", "Readaptación"],
    ["running", "Carrera"],
    ["partial", "Entrenamiento parcial"],
    ["full", "Entrenamiento completo"],
    ["available", "Disponible"],
  ];
  return (
    <section id="availability" className="longitudinal-section">
      <SectionHeading
        title="Estado y disponibilidad"
        subtitle="04 / Contexto registrado por el staff."
      />
      <div className="availability-overview">
        <StatusBadge status={status?.status} />
        <span>{status?.date ?? "Sin fecha de estado"}</span>
        <p>{status?.notes ?? "Sin notas de disponibilidad"}</p>
      </div>
      <div
        className="availability-strip"
        role="img"
        aria-label="Evolución diaria del estado de entrenamiento"
      >
        {history.availability
          .filter(
            (row) => row.date >= periodStart(end, period) && row.date <= end,
          )
          .toSorted((a, b) => a.date.localeCompare(b.date))
          .map((row) => (
            <span
              key={row.id}
              className={`availability-day ${row.status}`}
              tabIndex={0}
              aria-label={`${row.date}: ${availabilityLabel[row.status]}`}
              title={`${row.date}: ${availabilityLabel[row.status]}`}
            />
          ))}
      </div>
      <p className="small">
        Cada marca representa un día registrado: verde, disponible; ámbar,
        trabajo adaptado; azul claro, parcial; gris, no disponible; rojo,
        lesionado.
      </p>
      <div className="incident-columns">
        <section>
          <h3>Molestias actuales</h3>
          {extras?.complaints?.length ? (
            extras.complaints.map((item) => (
              <article key={item.id}>
                <strong>
                  {item.body_area} · {item.laterality ?? "Lado no especificado"}
                </strong>
                <p>
                  Intensidad: {format(item.intensity)} ·{" "}
                  {item.scale ?? "Escala sin especificar"}
                </p>
                <p>
                  Desde {item.since} ·{" "}
                  {item.trend ?? "Sin tendencia registrada"}
                </p>
                <p>
                  Entrenamiento:{" "}
                  {status
                    ? availabilityLabel[status.status]
                    : "Sin información"}
                </p>
              </article>
            ))
          ) : (
            <p className="muted">
              No hay información estructurada de zona, lateralidad ni
              intensidad. Consulta al jugador para completar el registro.
            </p>
          )}
        </section>
        <section>
          <h3>Restricciones del staff</h3>
          {extras?.restrictions?.length ? (
            <ul>
              {extras.restrictions.map((item) => (
                <li key={item.id}>
                  {item.description}
                  <small>
                    {" "}
                    · {item.recorded_by} · {item.recorded_at.slice(0, 10)}
                  </small>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">
              Sin restricciones manuales disponibles. No se deducen límites de
              contacto, sprint o minutos de las métricas.
            </p>
          )}
        </section>
      </div>
      {extras?.rtp ? (
        <div className="rtp-plan">
          <h3>Retorno a la práctica · RTP</h3>
          <ol>
            {stages.map(([key, label]) => (
              <li
                key={key}
                aria-current={extras.rtp?.stage === key ? "step" : undefined}
              >
                {label}
              </li>
            ))}
          </ol>
          <p className="small">
            Fase registrada por {extras.rtp.recorded_by} ·{" "}
            {extras.rtp.updated_at.slice(0, 10)}
          </p>
        </div>
      ) : (
        <p className="footnote">
          Plan RTP no disponible. Las fases requieren registro explícito del
          staff.
        </p>
      )}
    </section>
  );
}

export function PlayerTimeline({
  history,
  end,
  period,
  extras,
  player,
}: SectionProps & { player: Player }) {
  const [kind, setKind] = useState("all");
  const [visibleCount, setVisibleCount] = useState(20);
  const [selected, setSelected] = useState<string | null>(null);
  const start = periodStart(end, period);
  const timeline = [...events(history), ...(extras?.events ?? [])]
    .filter(
      (event) =>
        event.date >= start &&
        event.date <= end &&
        (kind === "all" || event.kind === kind),
    )
    .sort((a, b) => b.date.localeCompare(a.date));
  return (
    <section id="timeline" className="longitudinal-section">
      <SectionHeading
        title="Evolución y acontecimientos"
        subtitle={`05 / Eventos entre ${start} y ${end}.`}
      >
        <label className="field-label">
          Tipo de evento
          <select
            aria-label="Tipo de evento"
            value={kind}
            onChange={(event) => {
              setKind(event.target.value);
              setVisibleCount(20);
              setSelected(null);
            }}
          >
            {[
              ["all", "Todos"],
              ["session", "Entrenamientos / sesiones"],
              ["match", "Partidos"],
              ["alert", "Alertas y cambios"],
              ["soreness", "Molestias"],
              ["injury", "Lesiones"],
              ["test", "Tests"],
              ["rtp_start", "RTP"],
              ["availability", "Disponibilidad"],
              ["staff_review", "Revisiones del staff"],
            ].map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </SectionHeading>
      <EventTimeline
        events={timeline.slice(0, visibleCount)}
        selectedDate={selected}
        onSelect={(date) => setSelected(date === selected ? null : date)}
      />
      {timeline.length > visibleCount && (
        <button
          className="text-button"
          type="button"
          onClick={() => setVisibleCount((count) => count + 20)}
        >
          Ver más acontecimientos ({timeline.length - visibleCount})
        </button>
      )}
      {selected && (
        <div className="event-detail">
          <strong>{selected}</strong>
          {timeline
            .filter((event) => event.date === selected)
            .map((event) => (
              <p key={event.kind + event.id}>
                {event.title}: {event.detail}
              </p>
            ))}
        </div>
      )}
      <details className="legacy-events">
        <summary>Cambios y explicaciones del periodo</summary>
        <AlertTable
          alerts={history.alerts.filter(
            (alert) =>
              alert.occurred_at.slice(0, 10) >= start &&
              alert.occurred_at.slice(0, 10) <= end,
          )}
          names={{ [player.id]: player.display_name }}
        />
      </details>
      <details className="legacy-events">
        <summary>Anotaciones históricas del seguimiento</summary>
        <AlertTable
          alerts={(history.historicalAlerts ?? []).filter(
            (alert) =>
              alert.occurred_at.slice(0, 10) >= start &&
              alert.occurred_at.slice(0, 10) <= end,
          )}
          names={{ [player.id]: player.display_name }}
        />
      </details>
    </section>
  );
}
export function InjuryHistory({ history }: { history: PlayerHistory }) {
  return (
    <section id="injuries" className="longitudinal-section">
      <SectionHeading
        title="Histórico de lesiones"
        subtitle="06 / Registros de origen; días perdidos y recaída se muestran cuando están documentados."
      />
      {history.injuries.length ? (
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Histórico de lesiones</caption>
            <thead>
              <tr>
                {[
                  "Zona",
                  "Tipo",
                  "Lateralidad",
                  "Inicio",
                  "Fin",
                  "Días perdidos",
                  "Recaída",
                  "Mecanismo",
                ].map((label) => (
                  <th key={label}>{label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {history.injuries.map((item) => (
                <tr key={item.id}>
                  <td>{item.body_area ?? "—"}</td>
                  <td>{item.injury_type ?? "—"}</td>
                  <td>{item.laterality ?? "—"}</td>
                  <td>{item.start_date}</td>
                  <td>{item.end_date ?? "Abierta"}</td>
                  <td>{format(item.days_lost)}</td>
                  <td>
                    {item.recurrence == null
                      ? "—"
                      : item.recurrence
                        ? "Sí"
                        : "No"}
                  </td>
                  <td>{item.mechanism ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No hay lesiones registradas." />
      )}
    </section>
  );
}
export function ModelInsights() {
  return (
    <section id="model" className="longitudinal-section model-insights">
      <p className="eyebrow">07 / ANÁLISIS PREDICTIVO</p>
      <h2>No disponible</h2>
      <p>
        Esta funcionalidad se activará una vez exista suficiente histórico y se
        haya validado el modelo.
      </p>
    </section>
  );
}
