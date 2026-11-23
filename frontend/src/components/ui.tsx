/** Piezas de interfaz reutilizables (sin estado; sirven en servidor y cliente). */
import type { ReactNode } from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, CircleSlash } from "lucide-react";
import {
  ATTENTION_LABELS,
  TREND_LABELS,
  formatDay,
  formatDelta,
  formatNumber,
  metricDecimals,
  readingSummary,
  readingTone,
} from "@/lib/format";
import type { AttentionLevel, MetricReading } from "@/types";
import { InfoTip } from "@/components/player";

export function PageTitle({
  title,
  question,
  children,
}: {
  title: string;
  question: string;
  children?: ReactNode;
}) {
  return (
    <div className="page-title">
      <div>
        <h1>{title}</h1>
        <p>{question}</p>
      </div>
      {children}
    </div>
  );
}

/**
 * Sección. `description` solo para datos (p. ej. "21 de 25 respondieron"); la metodología
 * va en `help` (icono de información), no ocupando espacio fijo.
 */
export function Section({
  title,
  description,
  help,
  actions,
  children,
  id,
}: {
  title: string;
  description?: string;
  help?: string;
  actions?: ReactNode;
  children: ReactNode;
  id?: string;
}) {
  return (
    <section className="section" id={id} aria-labelledby={id ? `${id}-title` : undefined}>
      <div className="section-head">
        <div>
          <h2 id={id ? `${id}-title` : undefined}>
            {title}
            {help && <InfoTip text={help} />}
          </h2>
          {description && <p>{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

/** Nivel de atención: color semántico + texto (nunca solo color). */
export function AttentionBadge({ level }: { level: AttentionLevel }) {
  return (
    <span className={`badge badge-${level}`}>
      <span className="dot" aria-hidden />
      {ATTENTION_LABELS[level]}
    </span>
  );
}

export function TrendIcon({ trend }: { trend: MetricReading["trend"] }) {
  if (!trend) return null;
  const Icon =
    trend === "up" ? ArrowUpRight : trend === "down" ? ArrowDownRight : ArrowRight;
  return (
    <span className="trend" title={`Tendencia 7 días: ${TREND_LABELS[trend]}`}>
      <Icon size={14} aria-hidden />
      <span className="sr-only">Tendencia {TREND_LABELS[trend]}</span>
    </span>
  );
}

/** Celda compacta de tabla: valor actual, habitual y cambio. */
export function ReadingCell({ reading }: { reading: MetricReading }) {
  const decimals = metricDecimals(reading.metric);
  if (reading.value === null || reading.value === undefined)
    return <span className="muted">Sin dato</span>;
  const tone = readingTone(reading);
  return (
    <span className={`reading-cell tone-${tone}`} title={readingSummary(reading)}>
      <strong>{formatNumber(reading.value, decimals)}</strong>
      {reading.usual !== null && reading.usual !== undefined ? (
        <small>
          habitual {formatNumber(reading.usual, decimals)}
          <TrendIcon trend={reading.trend} />
        </small>
      ) : (
        <small>sin referencia</small>
      )}
    </span>
  );
}

/** Tarjeta de métrica: valor actual + referencia habitual + cambio + tendencia. */
export function ReadingCard({ reading, today }: { reading: MetricReading; today: string }) {
  const decimals = metricDecimals(reading.metric);
  const tone = readingTone(reading);
  const stale = reading.value_date && reading.value_date !== today;
  return (
    <article className={`reading-card tone-${tone}`}>
      <header>
        <h3>{reading.label}</h3>
        <span className="scale">{reading.scale}</span>
      </header>
      <p className="reading-value">
        {formatNumber(reading.value, decimals)}
        {reading.delta !== null && reading.delta !== undefined && (
          <span className="reading-delta">{formatDelta(reading.delta, decimals)}</span>
        )}
      </p>
      <p className="reading-status">{readingSummary(reading)}</p>
      <dl>
        <div>
          <dt>Valor habitual</dt>
          <dd>{formatNumber(reading.usual, decimals)}</dd>
        </div>
        <div>
          <dt>Rango habitual</dt>
          <dd>
            {reading.usual_low !== null && reading.usual_low !== undefined
              ? `${formatNumber(reading.usual_low, decimals)} – ${formatNumber(reading.usual_high, decimals)}`
              : "—"}
          </dd>
        </div>
        <div>
          <dt>Media 7 días</dt>
          <dd>
            {formatNumber(reading.recent_mean, decimals)} <TrendIcon trend={reading.trend} />
          </dd>
        </div>
      </dl>
      {stale && reading.value_date && (
        <p className="reading-note">Última respuesta: {formatDay(reading.value_date, false)}</p>
      )}
    </article>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty-state">
      <CircleSlash size={20} aria-hidden />
      <div>
        <strong>{title}</strong>
        {children && <p>{children}</p>}
      </div>
    </div>
  );
}

export function ErrorState({ message = "Sin respuesta de la API" }: { message?: string }) {
  return (
    <div className="error-state" role="alert">
      <strong>No se pudieron cargar los datos</strong>
      <p>{message}. Comprueba que el backend está en marcha y vuelve a intentarlo.</p>
    </div>
  );
}

export function StatTile({
  label,
  value,
  note,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  note?: string;
  tone?: "neutral" | "normal" | "attention" | "priority" | "no_data";
}) {
  return (
    <div className={`stat-tile stat-${tone}`}>
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
      {note && <span className="stat-note">{note}</span>}
    </div>
  );
}
