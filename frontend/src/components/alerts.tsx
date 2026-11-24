/**
 * Alertas: RESUMEN (fila compacta) -> CLIC -> DETALLE (señales con sus datos).
 * Todo el contenido llega del motor de alertas (pipeline) vía API; aquí solo se presenta.
 * Una alerta significa "hay algo que revisar", no "hay una lesión".
 */
import Link from "next/link";
import { ArrowDownRight, ArrowUpRight, ChevronRight } from "lucide-react";
import { FollowUpBadge, PlayerAvatar } from "@/components/player";
import { formatDay, formatNumber, metricDecimals, metricUnit } from "@/lib/format";
import type { Alert, Signal } from "@/types";

export function alertHref(alert: Alert) {
  return `/alerts/${encodeURIComponent(alert.alert_id)}`;
}

export function AlertRow({ alert, showPlayer = true }: { alert: Alert; showPlayer?: boolean }) {
  return (
    <li className={`alert-row level-${alert.level}${showPlayer ? "" : " no-player"}`}>
      <Link href={alertHref(alert)}>
        {showPlayer && <PlayerAvatar name={alert.player_name} photoUrl={alert.photo_url} size="sm" />}
        <span className="alert-row-main">
          {showPlayer && (
            <strong>
              {alert.player_name}
              {alert.position_label && <small> · {alert.position_label}</small>}
            </strong>
          )}
          <span className="alert-row-title">{alert.title}</span>
        </span>
        <FollowUpBadge level={alert.level} />
        <span className="alert-row-meta">
          {alert.n_signals} {alert.n_signals === 1 ? "cambio" : "cambios"}
        </span>
        <span className="alert-row-meta">{formatDay(alert.date, false)}</span>
        <span className={`status-chip status-${alert.status}`}>{alert.status_label}</span>
        <ChevronRight size={16} aria-hidden className="alert-row-go" />
      </Link>
    </li>
  );
}

export function AlertList({ alerts, showPlayer = true }: { alerts: Alert[]; showPlayer?: boolean }) {
  return (
    <ul className="alert-rows">
      {alerts.map((alert) => (
        <AlertRow key={alert.alert_id} alert={alert} showPlayer={showPlayer} />
      ))}
    </ul>
  );
}

function SignalFacts({ signal }: { signal: Signal }) {
  const decimals = metricDecimals(signal.metric);
  const unit = metricUnit(signal.metric);
  const hasReference = signal.usual !== null && signal.usual !== undefined;
  const Arrow = signal.direction === "up" ? ArrowUpRight : ArrowDownRight;
  return (
    <dl className="signal-facts-grid">
      {signal.value !== null && signal.value !== undefined && (
        <div>
          <dt>Actual</dt>
          <dd>
            {formatNumber(signal.value, decimals)}
            {unit}
          </dd>
        </div>
      )}
      {hasReference && (
        <div>
          <dt>Habitual</dt>
          <dd>
            {formatNumber(signal.usual, decimals)}
            {unit}
          </dd>
        </div>
      )}
      {hasReference && signal.delta !== null && signal.delta !== undefined && (
        <div>
          <dt>Cambio</dt>
          <dd className="signal-change">
            {signal.direction && <Arrow size={15} aria-hidden />}
            {/* Estado real (de la API) + magnitud: "Más dolor muscular de lo habitual · 1,3". */}
            {signal.state_label ?? "Cambio"} · {formatNumber(Math.abs(signal.delta), decimals)}
            {unit}
          </dd>
        </div>
      )}
      <div>
        <dt>Desde</dt>
        <dd>{formatDay(signal.since_date, false)}</dd>
      </div>
      {signal.streak > 1 && signal.signal_type !== "recent_complaint" && (
        <div>
          <dt>Registros seguidos</dt>
          <dd>{signal.streak}</dd>
        </div>
      )}
    </dl>
  );
}

/** Detalle: señales agrupadas por categoría, cada una con sus datos y su frase. */
export function AlertDetail({ alert }: { alert: Alert }) {
  const groups = alert.categories.map((category, index) => ({
    category,
    label: alert.category_labels[index],
    signals: alert.signals.filter((signal) => signal.category === category),
  }));
  return (
    <div className="alert-detail">
      {groups.map((group) => (
        <section key={group.category} className="alert-group">
          <h3>{group.label}</h3>
          {group.signals.map((signal) => (
            <article key={`${signal.signal_type}-${signal.metric}`} className={`signal-block level-${signal.level}`}>
              <header>
                <h4>{signal.label}</h4>
                <FollowUpBadge level={signal.level} />
              </header>
              <SignalFacts signal={signal} />
              <p>{signal.explanation}</p>
            </article>
          ))}
        </section>
      ))}
      {alert.context && (
        <section className="alert-group">
          <h3>Contexto</h3>
          <p className="alert-context">{alert.context}</p>
        </section>
      )}
    </div>
  );
}
