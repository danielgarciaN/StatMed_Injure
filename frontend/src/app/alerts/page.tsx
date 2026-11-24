/** Alertas — "¿Qué cambios relevantes se han detectado y por qué?" (resumen -> detalle) */
import { AlertList } from "@/components/alerts";
import { InfoTip } from "@/components/player";
import { EmptyState, ErrorState, PageTitle, Section, StatTile } from "@/components/ui";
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
  const pending = data.alerts.filter((alert) => alert.status === "pending").length;
  const rules = meta.data?.rules as Record<string, number | string> | undefined;
  const help = rules
    ? `Las alertas las genera el sistema, no vienen del dataset. Cada dato se compara con las ` +
      `últimas ${rules.reference_window_days} jornadas del propio jugador. Revisar: un dato sale ` +
      `${rules.attention_k} veces su variación habitual. Prioridad: ${rules.priority_k} veces, ` +
      `${rules.streak_for_priority} registros seguidos, ${rules.multi_signal_priority}+ cambios a la vez, ` +
      `molestia importante o molestia en los últimos ${rules.recent_complaint_days} días. ` +
      `Reglas de seguimiento ${rules.version}: criterios estadísticos y heurísticos de producto, pendientes de revisar con práctica profesional; no son umbrales clínicos validados.`
    : undefined;

  return (
    <>
      <PageTitle
        title="Alertas"
        question={`Cambios detectados en ${data.team.name} hasta el ${formatDay(data.date)}`}
      >
        {help && <InfoTip text={help} />}
      </PageTitle>
      <div className="stat-row narrow">
        <StatTile label={`Alertas en ${DAYS} días`} value={data.alerts.length} />
        <StatTile label="Prioridad" value={priority} tone="priority" />
        <StatTile label="Revisar" value={data.alerts.length - priority} tone="attention" />
        <StatTile label="Pendientes" value={pending} />
      </div>

      {data.alerts.length === 0 ? (
        <EmptyState title={`Sin alertas en los últimos ${DAYS} días`} />
      ) : (
        [...byDate.entries()].map(([date, items]) => (
          <Section key={date} title={formatDay(date)} description={`${items.length} ${items.length === 1 ? "alerta" : "alertas"}`}>
            <AlertList alerts={items} />
          </Section>
        ))
      )}
    </>
  );
}
