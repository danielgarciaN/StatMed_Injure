import Link from "next/link";
import { HeaderTeamSelector } from "./team-context";
import {
  ArrowUpRight,
  CircleHelp,
  CircleAlert,
  CalendarDays,
  Activity,
  UserRound,
  Shirt,
  HeartPulse,
  Check,
} from "lucide-react";
import type {
  Attention,
  MetricKey,
  Period,
  TimelineEvent,
} from "@/lib/monitoring";
import {
  attentionLabel,
  availabilityLabel,
  dateLabel,
  format,
  METRICS,
  signed,
} from "@/lib/monitoring";
import type { TeamOverview } from "@/types";

export function TimeRangeSelector({
  value,
  onChange,
}: {
  value: Period;
  onChange: (period: Period) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label="Periodo">
      {(
        [
          ["7", "7 días"],
          ["28", "28 días"],
          ["90", "3 meses"],
          ["season", "Temporada"],
        ] as const
      ).map(([period, label]) => (
        <button
          type="button"
          aria-pressed={value === period}
          className={value === period ? "selected" : ""}
          onClick={() => onChange(period)}
          key={period}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
export function MetricSelector({
  value,
  onChange,
}: {
  value: MetricKey;
  onChange: (metric: MetricKey) => void;
}) {
  return (
    <label className="field-label">
      Variable
      <select
        aria-label="Variable"
        value={value}
        onChange={(e) => onChange(e.target.value as MetricKey)}
      >
        {Object.entries(METRICS).map(([key, metric]) => (
          <option value={key} key={key}>
            {metric.label}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Topbar({
  title,
  date,
  period,
  onPeriod,
}: {
  title: string;
  date?: string;
  period?: Period;
  onPeriod?: (period: Period) => void;
}) {
  return (
    <header className="topbar">
      <div className="topbar-heading">
        <strong>{title}</strong>
        <span>Plantilla del club · Monitorización del rendimiento</span>
      </div>
      <div className="topbar-tools">
        <HeaderTeamSelector />
        {date && (
          <span className="last-updated">
            <CalendarDays size={14} />
            Datos actualizados hasta {dateLabel(date)} {date.slice(0, 4)}
          </span>
        )}
        {period && onPeriod && (
          <TimeRangeSelector value={period} onChange={onPeriod} />
        )}
        <span
          className="topbar-avatar"
          title="Staff · sin sesión personal"
          aria-label="Staff · sin sesión personal"
        >
          <UserRound size={21} />
        </span>
      </div>
    </header>
  );
}
export function PageHeading({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">ÁREA DE RENDIMIENTO</p>
        <h1>{title}</h1>
        <p className="muted">{description}</p>
      </div>
      {children}
    </div>
  );
}
export function SourceNote({
  sources,
  date,
}: {
  sources: TeamOverview["sources"];
  date?: string;
}) {
  const synthetic = sources.some((source) => source.kind === "synthetic");
  return (
    <div className="source-note">
      <span className={`badge ${synthetic ? "demo" : "neutral"}`}>
        {synthetic ? "Datos sintéticos" : "Datos de origen"}
      </span>
      <span>
        {date ? `Vista al ${dateLabel(date)} ${date.slice(0, 4)} · ` : ""}
        {sources.map((source) => source.name).join(", ") ||
          "Fuente no especificada"}
      </span>
      {synthetic && <span>Solo demostración de la interfaz</span>}
      <span className="engine-notice">
        {sources.length > 0 &&
        sources.every((source) => source.kind === "synthetic")
          ? "Jugadores y situaciones ficticias para probar la aplicación"
          : "Seguimiento automático pendiente de validación por el staff"}
      </span>
    </div>
  );
}
export function PlayerAvatar({
  name,
  photo,
  large = false,
}: {
  name: string;
  photo?: string | null;
  large?: boolean;
}) {
  const initials = name.startsWith("P0")
    ? name.slice(-2)
    : name
        .split(/\s+/)
        .slice(0, 2)
        .map((part) => part[0])
        .join("");
  return (
    <span className={`player-avatar ${large ? "large" : ""}`} aria-hidden>
      {photo ? (
        // Source URLs are optional; native image avoids introducing a host allow-list.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={photo} alt="" loading="lazy" referrerPolicy="no-referrer" />
      ) : (
        <>
          <Shirt className="avatar-shirt" strokeWidth={1} />
          <span className="avatar-initials">{initials}</span>
        </>
      )}
    </span>
  );
}
export function StatusBadge({ status }: { status: string | null | undefined }) {
  const tone =
    status === "available"
      ? "normal"
      : status === "modified" || status === "partial"
        ? "attention"
        : "neutral";
  return (
    <span className={`badge ${tone}`}>
      <span className="status-dot" />
      {status ? (availabilityLabel[status] ?? status) : "Sin datos"}
    </span>
  );
}
export function AttentionBadge({ level }: { level: Attention }) {
  return (
    <span className={`badge ${level === "unknown" ? "neutral" : level}`}>
      <span className="status-dot" />
      {attentionLabel[level]}
    </span>
  );
}
export function MetricCard({
  label,
  value,
  unit,
  note,
  baseline,
  change,
  help,
  children,
  tone = "neutral",
}: {
  label: string;
  value: number | string | null;
  unit?: string;
  note?: string;
  baseline?: string;
  change?: string;
  help?: string;
  children?: React.ReactNode;
  tone?: string;
}) {
  return (
    <article className={`metric-card ${tone}`}>
      <div className="metric-label">
        {label}
        {help && (
          <span tabIndex={0} className="metric-help" aria-label={help}>
            <CircleHelp size={14} />
            <span role="tooltip">{help}</span>
          </span>
        )}
      </div>
      <div className="metric-value" key={String(value)}>
        {typeof value === "number" ? format(value) : (value ?? "—")}
        {unit && value != null && <span>{unit}</span>}
      </div>
      {baseline && <div className="metric-baseline">{baseline}</div>}
      {change && <div className="metric-change">{change}</div>}
      {note && <p className="metric-note">{note}</p>}
      {children}
    </article>
  );
}
export function MetricHelp({ metric }: { metric: MetricKey }) {
  return (
    <span
      tabIndex={0}
      className="metric-help"
      aria-label={METRICS[metric].help}
    >
      <CircleHelp size={15} aria-hidden="true" />
      <span role="tooltip">{METRICS[metric].help}</span>
    </span>
  );
}
export function SectionHeading({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="section-heading">
      <div>
        <h2>{title}</h2>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}
export function EmptyState({
  title = "No hay datos disponibles para este periodo.",
  detail,
}: {
  title?: string;
  detail?: string;
}) {
  return (
    <div className="empty-state">
      <Activity size={24} aria-hidden />
      <p>{title}</p>
      {detail && <small>{detail}</small>}
    </div>
  );
}
export function ErrorState({ message }: { message: string }) {
  return (
    <div className="error-state" role="alert">
      <CircleAlert size={22} />
      <div>
        <strong>No se pudieron cargar los datos</strong>
        <p>{message}</p>
        <a href="">Volver a intentar</a>
      </div>
    </div>
  );
}
export function LoadingState() {
  return (
    <div className="page-content" role="status" aria-busy="true">
      <p className="eyebrow">STATMED</p>
      <h1>Cargando datos…</h1>
      <div className="metrics-grid">
        {[0, 1, 2, 3].map((n) => (
          <div className="skeleton" key={n} />
        ))}
      </div>
      <div className="skeleton tall" />
    </div>
  );
}
export function Sparkline({
  values,
  label = "Tendencia",
  tone = "blue",
}: {
  values: (number | null)[];
  label?: string;
  tone?: string;
}) {
  const valid = values.filter((v): v is number => v != null);
  if (valid.length < 2)
    return <span className="muted small">Sin tendencia</span>;
  const low = Math.min(...valid),
    high = Math.max(...valid);
  const points = values.map((v, i) =>
    v == null
      ? null
      : `${(i / Math.max(values.length - 1, 1)) * 110 + 2},${30 - ((v - low) / (high - low || 1)) * 24}`,
  );
  const segments: string[][] = [[]];
  points.forEach((point) => {
    if (point == null) segments.push([]);
    else segments[segments.length - 1].push(point);
  });
  return (
    <svg
      className={`sparkline ${tone}`}
      viewBox="0 0 114 34"
      role="img"
      aria-label={label}
    >
      {segments
        .filter((segment) => segment.length)
        .map((segment, i) => (
          <polyline
            key={i}
            points={segment.join(" ")}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          />
        ))}
    </svg>
  );
}
export function EventTimeline({
  events,
  selectedDate,
  onSelect,
}: {
  events: TimelineEvent[];
  selectedDate?: string | null;
  onSelect: (date: string) => void;
}) {
  if (!events.length)
    return <EmptyState title="No hay eventos registrados en este periodo." />;
  return (
    <ol className="event-timeline">
      {events.map((event) => (
        <li key={`${event.kind}-${event.id}`}>
          <button
            type="button"
            className={`event event-${event.kind} ${event.title === "Disponible" ? "event-available" : ""} ${event.tone} ${selectedDate === event.date ? "selected" : ""}`}
            title={event.detail}
            onClick={() => onSelect(event.date)}
            aria-pressed={selectedDate === event.date}
          >
            <span className="event-dot">
              {event.kind === "session" ? (
                <Activity size={14} />
              ) : event.kind === "injury" ? (
                <HeartPulse size={14} />
              ) : event.kind === "availability" ? (
                <Check size={14} />
              ) : (
                <CircleAlert size={14} />
              )}
            </span>
            <time dateTime={event.date}>{dateLabel(event.date)}</time>
            <strong>{event.title}</strong>
            <span>{event.detail}</span>
          </button>
        </li>
      ))}
    </ol>
  );
}
export function ContextNote() {
  return (
    <aside className="context-note">
      <Activity size={20} />
      <div>
        <strong>El mejor punto de comparación es el propio jugador.</strong>
        <p>
          Referencia: sus registros de las últimas 4 semanas. No determina un
          nivel de riesgo.
        </p>
      </div>
      <Link href="/analysis" prefetch={false}>
        Explorar análisis <ArrowUpRight size={16} />
      </Link>
    </aside>
  );
}
export function Delta({
  value,
  suffix = "%",
}: {
  value: number | null;
  suffix?: string;
}) {
  return (
    <span className={`delta ${value == null ? "missing" : ""}`}>
      {value == null ? "Sin comparación" : `${signed(value)}${suffix}`}
    </span>
  );
}
