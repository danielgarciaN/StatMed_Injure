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

/** En bienestar, más alto = mejor: subir es favorable. Solo es color, no un juicio. */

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
          description={`${counts.reported_today} de ${counts.squad} cuestionarios hoy`}
          help="Media del equipo hoy frente a la media de los 7 días anteriores. Bienestar medio = media de fatiga, ánimo, calidad del sueño, dolor muscular y estrés (1–5, más alto = mejor)."
        >
          {counts.reported_today === 0 ? (
            <EmptyState title="Sin cuestionarios en esta fecha" />
          ) : (
            <>
              <div className="team-index">
                <div>
                  <span className="team-index-label">{data.wellness_index.label}</span>
                  <strong>
                    {formatNumber(data.wellness_index.team_mean)}
                    <small> / 5</small>
                  </strong>
                </div>
                <div>
                  <span className="team-index-label">Últimos 7 días</span>
                  <span className="team-index-value">{formatNumber(data.wellness_index.team_mean_7d)}</span>
                </div>
                <div>
                  <span className="team-index-label">Cambio</span>
                  <span className={`team-index-value tone-text-${data.wellness_index.tone}`}>
                    {data.wellness_index.change_label ?? "—"}
                  </span>
                </div>
              </div>
              <table className="table compact">
                <thead>
                  <tr>
                    <th>Indicador</th>
                    <th className="num">Hoy</th>
                    <th className="num">Últimos 7 días</th>
                    <th className="num">Cambio</th>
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
                      <td className="num">{formatNumber(item.team_mean_7d)}</td>
                      <td className={`num tone-text-${item.tone}`}>{item.change_label ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </Section>
      </div>

      {data.recovery.available && (
        <Section
          id="recuperacion"
          title="Recuperación prevista · mañana"
          actions={<span className="source-chip model">Machine Learning · modelo aprobado</span>}
          help="Modelo de recuperación: estima qué jugadores marcarán mañana más dolor muscular de lo habitual para ellos. Independiente de las alertas y del modelo de lesión. No es un diagnóstico."
        >
          <div className="stat-row narrow">
            <StatTile label="Atención" value={data.recovery.elevated} tone="priority" />
            <StatTile label="Seguimiento" value={data.recovery.moderate} tone="attention" />
            <StatTile label="Normal" value={data.recovery.low} tone="normal" />
            <StatTile label="Datos insuficientes" value={data.recovery.insufficient_data} tone="no_data" />
          </div>
          <p className="muted">
            {data.recovery.players_scored} jugadores con cuestionario hoy · modelo {data.recovery.model_version}
          </p>
          {data.model_highlights > 0 && (
            <Link className="text-link" href="/predictions">
              {data.model_highlights} {data.model_highlights === 1 ? "jugador destacado" : "jugadores destacados"} por
              los modelos para mañana → Predicciones
            </Link>
          )}
        </Section>
      )}

      {data.model.available && (
        <Section
          id="modelo"
          title="Predicción del modelo"
          actions={<span className="source-chip model">Machine Learning</span>}
          help={`Estimación del modelo para los próximos ${data.model.horizon_days} días a partir de patrones que precedieron molestias en el histórico. Independiente de las alertas del seguimiento diario. No es un diagnóstico.`}
        >
          <div className="stat-row narrow">
            <StatTile label="Nivel elevado" value={data.model.elevated} tone="priority" />
            <StatTile label="Nivel moderado" value={data.model.moderate} tone="attention" />
            <StatTile label="Nivel bajo" value={data.model.low} tone="normal" />
          </div>
          <p className="muted">Modelo {data.model.model_version} · {data.model.players_scored} jugadores con predicción hoy</p>
        </Section>
      )}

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
