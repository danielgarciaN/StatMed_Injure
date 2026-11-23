/** Dashboard — "¿Cómo está mi plantilla?" */
import Link from "next/link";
import { TeamTrend } from "@/components/charts";
import {
  AlertCard,
  AttentionBadge,
  EmptyState,
  ErrorState,
  PageTitle,
  Section,
  StatTile,
} from "@/components/ui";
import { api, safely } from "@/lib/api";
import { formatDay, formatNumber } from "@/lib/format";
import { getSession } from "@/lib/session";

export const metadata = { title: "Dashboard" };

export default async function DashboardPage() {
  const session = await getSession();
  const { data, error } = await safely(api.dashboard(session.team.team_id, session.date));
  if (!data) return <ErrorState message={error} />;
  const { counts } = data;

  return (
    <>
      <PageTitle
        title="Dashboard"
        question={`¿Cómo está ${data.team.name} el ${formatDay(data.date)}?`}
      />

      <div className="stat-row">
        <StatTile label="Jugadoras en plantilla" value={counts.squad} note="con datos en esta fecha" />
        <StatTile label="Sin cambios relevantes" value={counts.normal} tone="normal" />
        <StatTile label="Atención" value={counts.attention} tone="attention" note="conviene revisar" />
        <StatTile label="Prioridad" value={counts.priority} tone="priority" note="revisar primero" />
        <StatTile
          label="Con molestia abierta"
          value={counts.with_complaint}
          note="reportada por la jugadora"
        />
        <StatTile
          label="Sin datos recientes"
          value={counts.no_data}
          tone="no_data"
          note="7 días sin registros"
        />
      </div>

      <div className="two-columns">
        <Section
          id="atencion"
          title="Jugadoras que requieren atención"
          description="Cambios detectados hoy o ayer respecto a lo habitual de cada una."
        >
          {data.attention_players.length === 0 ? (
            <EmptyState title="Ninguna jugadora con alertas vigentes">
              No se han detectado cambios relevantes hoy ni ayer.
            </EmptyState>
          ) : (
            <ul className="attention-list">
              {data.attention_players.map((player) => (
                <li key={player.player_id}>
                  <Link href={`/analysis?player=${encodeURIComponent(player.player_id)}`}>
                    <span className="attention-name">{player.player_name}</span>
                    <AttentionBadge level={player.attention_level} />
                    <span className="attention-title">{player.alert_title}</span>
                    {player.condition !== "no_issues" && (
                      <span className="attention-condition">{player.condition_label}</span>
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link className="text-link" href="/alerts">
            Ver todas las alertas y su explicación
          </Link>
        </Section>

        <Section
          id="bienestar"
          title="Bienestar del equipo hoy"
          description={`${counts.reported_today} de ${counts.squad} jugadoras han respondido el cuestionario.`}
        >
          {counts.reported_today === 0 ? (
            <EmptyState title="Sin cuestionarios en esta fecha" />
          ) : (
            <table className="table compact">
              <thead>
                <tr>
                  <th>Indicador</th>
                  <th className="num">Media hoy</th>
                  <th className="num">Habitual</th>
                  <th className="num">Peor que su rango</th>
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
                        <span className="muted">ninguna</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>
      </div>

      <Section
        id="tendencias"
        title="Tendencias de equipo · últimas 4 semanas"
        description="Media diaria de las jugadoras de la plantilla. Cada gráfico tiene su propia escala."
      >
        <div className="chart-grid">
          <figure>
            <figcaption>Carga media por jugadora (UA)</figcaption>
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
            <figcaption>Alertas generadas por día</figcaption>
            <TeamTrend points={data.trend} dataKey="alerts" name="Alertas" kind="bar" />
          </figure>
        </div>
      </Section>

      {data.recent_alerts.length > 0 && (
        <Section
          id="alertas"
          title="Alertas más recientes"
          description="Qué se detectó, desde cuándo y con qué valor habitual se compara."
        >
          <div className="alert-grid">
            {data.recent_alerts.slice(0, 4).map((alert) => (
              <AlertCard key={alert.alert_id} alert={alert} />
            ))}
          </div>
        </Section>
      )}
    </>
  );
}
