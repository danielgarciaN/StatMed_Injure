"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowUpRight, Check, X, Search } from "lucide-react";
import {
  EmptyState,
  MetricCard,
  PageHeading,
  SourceNote,
  Topbar,
} from "@/components/monitoring-ui";
import {
  alertLevelLabel,
  alertStatusLabel,
  dateLabel,
  format,
  percentChange,
  periodStart,
  signed,
  sortAlerts,
  type Period,
} from "@/lib/monitoring";
import type { Alert, Player, TeamOverview } from "@/types";

export function AlertCard({ alert }: { alert: Alert }) {
  const change = percentChange(
    alert.current_value ?? null,
    alert.baseline_value ?? null,
  );
  return (
    <article className="alert-card" id={`alert-${alert.id}`}>
      <div className="alert-card-heading">
        <span
          className={`badge ${alert.severity === "high" ? "high" : "attention"}`}
        >
          {alert.engine_mode === "demo"
            ? "Seguimiento · Demo"
            : alertLevelLabel[alert.severity]}
        </span>
        <strong>{alert.metric ?? "Cambio registrado"}</strong>
        <span className="badge neutral">{alertStatusLabel[alert.status]}</span>
        <time dateTime={alert.occurred_at}>
          {dateLabel(alert.occurred_at)} · {alert.occurred_at.slice(11, 16)} UTC
        </time>
      </div>
      <h3>Qué ha cambiado</h3>
      <p>{alert.reason}</p>
      <p className="small">
        Detectado el {dateLabel(alert.occurred_at)}. Las variables relacionadas
        aparecen en el detalle.
      </p>
      {alert.signals?.length ? (
        <div className="signal-list">
          <p className="small">
            Qué hemos detectado · cambios respecto a sus registros habituales
          </p>
          {alert.signals.map((signal) => (
            <section className="signal-detail" key={signal.metric}>
              <h3>{signal.label}</h3>
              <p>{signal.explanation}</p>
              <div className="alert-values">
                <span>
                  Actual
                  <strong>
                    {format(signal.current)} {signal.unit}
                  </strong>
                </span>
                <span>
                  Valor habitual individual
                  <strong>
                    {format(signal.baseline)} {signal.unit}
                  </strong>
                </span>
                <span>
                  Diferencia
                  <strong>
                    {signed(signal.delta)} {signal.unit}
                  </strong>
                </span>
                <span>
                  Cambio
                  <strong>
                    {signal.percentChange == null
                      ? "Sin comparación"
                      : `${signed(signal.percentChange)} %`}
                  </strong>
                </span>
                <span>
                  Tendencia · 3 registros
                  <strong>
                    {signed(signal.trend)} {signal.unit}
                  </strong>
                </span>
              </div>
              <p className="small">
                Referencia: {signal.from} — {signal.through} ·{" "}
                {signal.sampleDays} días observados
                {signal.scale?.startsWith("demo-1-5")
                  ? " · Escala 1–5"
                  : signal.scale
                    ? ` · Escala: ${signal.scale}`
                    : ""}
              </p>
            </section>
          ))}
        </div>
      ) : (
        <div className="alert-values">
          <span>
            Valor actual<strong>{format(alert.current_value)}</strong>
          </span>
          <span>
            Valor habitual de origen
            <strong>{format(alert.baseline_value)}</strong>
          </span>
          <span>
            Cambio calculado
            <strong>{change == null ? "—" : `${signed(change)} %`}</strong>
          </span>
          <span>
            Tipo
            <strong>
              {alert.alert_type === "software_demo"
                ? "Demostración"
                : alert.alert_type}
            </strong>
          </span>
        </div>
      )}
      <div className="alert-actions">
        <button
          disabled
          title="Guardar revisiones no está disponible en esta demostración."
        >
          <Check size={15} />
          Marcar revisada
        </button>
        <button
          disabled
          title="Guardar revisiones no está disponible en esta demostración."
        >
          <X size={15} />
          Descartar
        </button>
        <span>
          Revisión no habilitada · los estados se consultan en modo lectura.
        </span>
      </div>
    </article>
  );
}

export function AlertTable({
  alerts,
  names,
}: {
  alerts: Alert[];
  names: Record<string, string>;
}) {
  const [expanded, setExpanded] = useState<string | null>(null);
  if (!alerts.length)
    return <EmptyState title="No existen alertas para estos filtros." />;
  return (
    <div className="table-scroll">
      <table>
        <caption className="sr-only">Alertas priorizadas</caption>
        <thead>
          <tr>
            {[
              "Jugador",
              "Nivel",
              "Tipo",
              "Métrica",
              "Cambio",
              "Fecha",
              "Estado",
              "Detalle",
            ].map((heading) => (
              <th key={heading}>{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sortAlerts(alerts).map((alert) => (
            <AlertTableEntry
              key={alert.id}
              alert={alert}
              name={names[alert.player_id] ?? "Ver jugador"}
              expanded={expanded === alert.id}
              onToggle={() =>
                setExpanded(expanded === alert.id ? null : alert.id)
              }
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}
function AlertTableEntry({
  alert,
  name,
  expanded,
  onToggle,
}: {
  alert: Alert;
  name: string;
  expanded: boolean;
  onToggle: () => void;
}) {
  const change = percentChange(
    alert.current_value ?? null,
    alert.baseline_value ?? null,
  );
  return (
    <>
      <tr>
        <td>
          <Link
            className="player-name"
            prefetch={false}
            href={`/players/${alert.player_id}#alerts`}
          >
            {name}
          </Link>
        </td>
        <td>
          <span
            className={`badge ${alert.severity === "high" ? "high" : "attention"}`}
          >
            {alert.engine_mode === "demo"
              ? "Seguimiento"
              : alertLevelLabel[alert.severity]}
          </span>
        </td>
        <td>
          {alert.engine_mode === "demo"
            ? "Cambio a revisar"
            : alert.alert_type === "software_demo"
              ? "Demostración"
              : alert.alert_type}
        </td>
        <td>
          {alert.signals ? (
            <>
              <strong>{alert.signals.length} cambios</strong>
              <span className="cell-note">
                {alert.signals
                  .map(
                    (signal) =>
                      `${signal.label} ${signal.delta > 0 ? "↑" : "↓"}`,
                  )
                  .join(" · ")}
              </span>
            </>
          ) : (
            (alert.metric ?? "No especificada")
          )}
        </td>
        <td>
          {alert.signals && alert.signals.length > 1
            ? "Ver cambios"
            : change == null
              ? "—"
              : `${signed(change)} %`}
        </td>
        <td>{dateLabel(alert.occurred_at)}</td>
        <td>
          <span className="badge neutral">
            {alertStatusLabel[alert.status]}
          </span>
        </td>
        <td>
          <button
            className="text-button"
            onClick={onToggle}
            aria-expanded={expanded}
            aria-controls={`detail-${alert.id}`}
          >
            {expanded ? "Cerrar" : "Ver detalle"} <ArrowUpRight size={14} />
          </button>
        </td>
      </tr>
      {expanded && (
        <tr id={`detail-${alert.id}`}>
          <td colSpan={8}>
            <AlertCard alert={alert} />
          </td>
        </tr>
      )}
    </>
  );
}

export function AlertsView({
  alerts,
  players,
  overview,
}: {
  alerts: Alert[];
  players: Player[];
  overview: TeamOverview;
}) {
  const [level, setLevel] = useState("all");
  const [status, setStatus] = useState("all");
  const [query, setQuery] = useState("");
  const [period, setPeriod] = useState<Period>("28");
  const names = Object.fromEntries(
    players.map((player) => [player.id, player.display_name]),
  );
  const end =
    alerts
      .map((alert) => alert.occurred_at.slice(0, 10))
      .sort()
      .at(-1) ?? overview.as_of;
  const inPeriod = alerts.filter(
    (alert) =>
      alert.occurred_at.slice(0, 10) >= periodStart(end, period) &&
      alert.occurred_at.slice(0, 10) <= end,
  );
  const filtered = inPeriod.filter(
    (alert) =>
      (level === "all" || alert.severity === level) &&
      (status === "all" || alert.status === status) &&
      (names[alert.player_id] ?? "")
        .toLocaleLowerCase("es")
        .includes(query.trim().toLocaleLowerCase("es")),
  );
  return (
    <>
      <Topbar title="Alertas" date={end} period={period} onPeriod={setPeriod} />
      <div className="page-content">
        <PageHeading
          title="Alertas"
          description="Qué ha cambiado y desde cuándo, para preparar la revisión del equipo."
        />
        <SourceNote sources={overview.sources} date={end} />
        <div className="metrics-grid">
          <MetricCard
            label="Pendientes"
            value={inPeriod.filter((a) => a.status === "pending").length}
            note="En el periodo seleccionado"
          />
          <MetricCard
            label="Altas pendientes"
            value={
              inPeriod.filter(
                (a) => a.status === "pending" && a.severity === "high",
              ).length
            }
            tone="high"
            note="Revisión prioritaria"
          />
          <MetricCard
            label="Revisadas"
            value={inPeriod.filter((a) => a.status === "reviewed").length}
            note="Estado guardado en origen"
          />
          <MetricCard
            label="Descartadas"
            value={inPeriod.filter((a) => a.status === "dismissed").length}
            note="Estado guardado en origen"
          />
        </div>
        <section className="panel">
          <div className="tabs" role="group" aria-label="Nivel de alertas">
            {[
              ["all", "Todas"],
              ["high", "Alta"],
              ["medium", "Media"],
              ["low", "Seguimiento"],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setLevel(key)}
                aria-pressed={level === key}
                className={level === key ? "active" : ""}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="table-filters">
            <label className="search-field">
              <Search size={17} />
              <input
                type="search"
                aria-label="Buscar alertas por jugador"
                placeholder="Buscar jugador…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <label className="field-label">
              Estado de alerta
              <select
                aria-label="Estado de alerta"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
              >
                <option value="all">Todos los estados</option>
                <option value="pending">Pendientes</option>
                <option value="reviewed">Revisadas</option>
                <option value="dismissed">Descartadas</option>
              </select>
            </label>
            <button
              className="text-button"
              onClick={() => {
                setLevel("all");
                setStatus("all");
                setQuery("");
              }}
            >
              Limpiar filtros
            </button>
          </div>
          <AlertTable alerts={filtered} names={names} />
          <div className="table-footer" aria-live="polite">
            {filtered.length} alertas · {dateLabel(periodStart(end, period))} —{" "}
            {dateLabel(end)}
          </div>
        </section>
        <p className="footnote">
          Esta información sirve como apoyo al seguimiento del jugador y no
          sustituye la valoración del staff.
        </p>
      </div>
    </>
  );
}
