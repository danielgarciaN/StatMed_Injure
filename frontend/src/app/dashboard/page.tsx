/** Dashboard — "¿Cómo está mi plantilla?" */
import Link from "next/link";
import { AlertList } from "@/components/alerts";
import { TeamTrend } from "@/components/charts";
import { ConditionChip, FollowUpBadge, PlayerAvatar } from "@/components/player";
import { EmptyState, ErrorState, PageTitle, Section, StatTile } from "@/components/ui";
import { api, safely } from "@/lib/api";
import { formatDay, formatNumber } from "@/lib/format";
import { getSession } from "@/lib/session";

export const metadata = { title: "Dashboard" };

export default async function DashboardPage() {
  const session = await getSession();
  const { data, error } = await safely(api.dashboard(session.team.team_id, session.date));
  if (!data) return <ErrorState message={error} />;
  const { counts, window } = data;

  return (
    <>
      <PageTitle title="Dashboard" question={`${data.team.name} · ${formatDay(data.date)}`} />

      <div className="stat-row">
        <StatTile label="Jugadores" value={counts.squad} />
        <StatTile label="Sin cambios" value={counts.normal} tone="normal" />
        <StatTile label="Revisar" value={counts.attention} tone="attention" />
        <StatTile label="Prioridad" value={counts.priority} tone="priority" />
        <StatTile label="Con molestia abierta" value={counts.with_complaint} />
        <StatTile
          label="Sin datos recientes"
          value={counts.no_data}
          tone="no_data"
          note={`${window.no_data_days} días sin registros`}
        />
      </div>

      <div className="two-columns">
        <Section
          id="atencion"
          title="Jugadores a revisar"
          help={`Alertas de los últimos ${window.alert_active_days} días. Cada dato se compara con las últimas ${window.reference_window_days} jornadas del propio jugador.`}
        >
          {data.attention_players.length === 0 ? (
            <EmptyState title="Ningún jugador con alertas vigentes" />
          ) : (
            <ul className="attention-list">
              {data.attention_players.map((player) => (
                <li key={player.player_id}>
                  <Link href={`/analysis?player=${encodeURIComponent(player.player_id)}`}>
                    <PlayerAvatar name={player.player_name} photoUrl={player.photo_url} size="sm" />
                    <span className="attention-name">
                      {player.player_name}
                      {player.position_label && <small>{player.position_label}</small>}
                    </span>
                    <FollowUpBadge level={player.attention_level} />
                    <span className="attention-title">{player.alert_title}</span>
                    {player.condition !== "no_issues" && (
                      <ConditionChip condition={player.condition} label={player.condition_label} />
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link className="text-link" href="/alerts">
            Ver todas las alertas
          </Link>
        </Section>

        <Section
          id="bienestar"
          title="Bienestar del equipo"
          description={`${counts.reported_today} de ${counts.squad} cuestionarios completados hoy`}
          help="Media del equipo hoy frente a la media de sus valores habituales. Más alto = mejor."
        >
          {counts.reported_today === 0 ? (
            <EmptyState title="Sin cuestionarios en esta fecha" />
          ) : (
            <table className="table compact">
              <thead>
                <tr>
                  <th>Indicador</th>
                  <th className="num">Hoy</th>
                  <th className="num">Habitual</th>
                  <th className="num">Por debajo de su rango</th>
                </tr>
              </thead>
              <tbody>
                {data.wellness.map((item) => (
                  <tr key={item.metric}>
                    <td>
                      {item.label}
                      <small className="scale">{item.scale}</small>
                    </td>
                    <td className="num">{formatNumber(item.team_mean)}</td>
                    <td className="num">{formatNumber(item.team_usual)}</td>
                    <td className="num">
                      {item.below_usual > 0 ? (
                        <span className="count-attention">
                          {item.below_usual} de {item.n_reported}
                        </span>
                      ) : (
                        <span className="muted">0</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>
      </div>

      <Section id="tendencias" title="Tendencia del equipo · 4 semanas" help="Media diaria de los jugadores de la plantilla. Cada gráfico tiene su propia escala.">
        <div className="chart-grid">
          <figure>
            <figcaption>Carga media por jugador (UA)</figcaption>
            <TeamTrend points={data.trend} dataKey="load_mean" name="Carga media" kind="bar" />
          </figure>
          <figure>
            <figcaption>Disposición para entrenar (1–10)</figcaption>
            <TeamTrend
              points={data.trend}
              dataKey="readiness_mean"
              name="Disposición media"
              kind="line"
              decimals={1}
              domain={[1, 10]}
            />
          </figure>
          <figure>
            <figcaption>Alertas por día</figcaption>
            <TeamTrend points={data.trend} dataKey="alerts" name="Alertas" kind="bar" />
          </figure>
        </div>
      </Section>

      {data.recent_alerts.length > 0 && (
        <Section id="alertas" title="Alertas vigentes">
          <AlertList alerts={data.recent_alerts.slice(0, 6)} />
        </Section>
      )}
    </>
  );
}
