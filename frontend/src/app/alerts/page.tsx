/** Alertas — "¿Qué cambios relevantes se han detectado y por qué?" */
import { AlertCard, EmptyState, ErrorState, PageTitle, Section, StatTile } from "@/components/ui";
import { api, safely } from "@/lib/api";
import { formatDay } from "@/lib/format";
import { getSession } from "@/lib/session";
import type { Alert } from "@/types";

export const metadata = { title: "Alertas" };
const DAYS = 14;

export default async function AlertsPage() {
  const session = await getSession();
  const [alerts, meta] = await Promise.all([
    safely(api.alerts(session.team.team_id, session.date, DAYS)),
    safely(api.meta()),
  ]);
  if (!alerts.data) return <ErrorState message={alerts.error} />;
  const { data } = alerts;
  const byDate = new Map<string, Alert[]>();
  for (const alert of data.alerts) byDate.set(alert.date, [...(byDate.get(alert.date) ?? []), alert]);
  const priority = data.alerts.filter((alert) => alert.level === "priority").length;
  const rules = meta.data?.rules as Record<string, number | string> | undefined;

  return (
    <>
      <PageTitle
        title="Alertas"
        question={`¿Qué cambios relevantes se han detectado en ${data.team.name} y por qué?`}
      />
      <div className="stat-row narrow">
        <StatTile label={`Alertas en ${DAYS} días`} value={data.alerts.length} note={`hasta el ${formatDay(data.date)}`} />
        <StatTile label="Prioridad" value={priority} tone="priority" />
        <StatTile label="Atención" value={data.alerts.length - priority} tone="attention" />
      </div>

      <details className="rules-note">
        <summary>Cómo se generan estas alertas</summary>
        <p>
          Una alerta no es una lesión ni una predicción: indica que un dato de la jugadora se ha
          salido de lo que es habitual <em>para ella</em>. Lo habitual se calcula con sus 28 días
          anteriores (mínimo 10 respuestas); sin ese histórico no se genera alerta.
        </p>
        {rules && (
          <ul>
            <li>
              <strong>Atención:</strong> un indicador de bienestar cae más de {rules.attention_k}{" "}
              veces su variación personal por debajo de lo habitual, o la carga semanal lo supera
              en la misma medida.
            </li>
            <li>
              <strong>Prioridad:</strong> la caída supera {rules.priority_k} veces su variación,
              se repite en {rules.streak_for_priority} respuestas seguidas, coinciden{" "}
              {rules.multi_signal_priority} o más señales el mismo día, o la jugadora reporta
              una molestia importante.
            </li>
            <li>
              Reglas versión {rules.version}: son criterios de producto ajustables, pendientes de
              validar con el fisioterapeuta; no son umbrales clínicos.
            </li>
          </ul>
        )}
      </details>

      {data.alerts.length === 0 ? (
        <EmptyState title="Sin alertas en este periodo">
          No se han detectado cambios relevantes en los últimos {DAYS} días.
        </EmptyState>
      ) : (
        [...byDate.entries()].map(([date, items]) => (
          <Section key={date} title={formatDay(date)} description={`${items.length} alertas`}>
            <div className="alert-grid">
              {items.map((alert) => (
                <AlertCard key={alert.alert_id} alert={alert} />
              ))}
            </div>
          </Section>
        ))
      )}
    </>
  );
}
