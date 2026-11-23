/** Análisis — "¿Qué le pasa a esta jugadora y cómo ha evolucionado?" (una página, scroll continuo) */
import { BarSeries, LoadChart, WeeklyLoadChart, WellnessChart } from "@/components/charts";
import {
  AlertCard,
  AttentionBadge,
  EmptyState,
  ErrorState,
  PageTitle,
  ReadingCard,
  Section,
  StatTile,
} from "@/components/ui";
import { ModelInsightsSection } from "@/features/model-insights";
import { PlayerPicker } from "@/features/player-picker";
import { TimelineList } from "@/features/timeline";
import { api, safely } from "@/lib/api";
import { formatDay, formatNumber } from "@/lib/format";
import { getSession } from "@/lib/session";

export const metadata = { title: "Análisis" };

const SERIES_DAYS = 120;
const SCALE_DOMAIN: Record<string, [number, number] | undefined> = {
  readiness: [1, 10],
  fatigue: [1, 5],
  soreness: [1, 5],
  sleep_quality: [1, 5],
  stress: [1, 5],
  mood: [1, 5],
  sleep_duration_h: undefined,
};
const ANCHORS = [
  ["carga", "Carga y exposición"],
  ["bienestar", "Bienestar"],
  ["rendimiento", "Rendimiento físico"],
  ["estado", "Estado"],
  ["timeline", "Cronología"],
  ["lesiones", "Molestias"],
  ["modelo", "Modelo"],
];

export default async function AnalysisPage({
  searchParams,
}: {
  searchParams: Promise<{ player?: string }>;
}) {
  const [{ player: requested }, session] = await Promise.all([searchParams, getSession()]);
  const squad = await safely(api.squad(session.team.team_id, session.date));
  if (!squad.data) return <ErrorState message={squad.error} />;
  const players = squad.data.players;
  const selected = players.find((item) => item.player_id === requested) ?? players[0];

  if (!selected)
    return (
      <>
        <PageTitle title="Análisis" question="¿Qué le pasa a esta jugadora y cómo ha evolucionado?" />
        <EmptyState title="No hay jugadoras con datos en esta fecha">
          Elige otra fecha de consulta en la cabecera.
        </EmptyState>
      </>
    );

  const id = selected.player_id;
  const [profile, series, timeline, injuries, model] = await Promise.all([
    safely(api.player(id, session.date)),
    safely(api.series(id, session.date, SERIES_DAYS)),
    safely(api.timeline(id, session.date, 60)),
    safely(api.injuries(id, session.date)),
    safely(api.modelInsights()),
  ]);
  if (!profile.data) return <ErrorState message={profile.error} />;
  const { data } = profile;
  const points = series.data?.points ?? [];
  const hasLoad = points.some((point) => point.n_sessions > 0);

  return (
    <>
      <PageTitle title="Análisis" question="¿Qué le pasa a esta jugadora y cómo ha evolucionado?">
        <PlayerPicker players={players} selected={id} />
      </PageTitle>

      <section className="player-header">
        <div>
          <h2>{data.player.player_name}</h2>
          <p>
            {data.player.team_name} · con datos desde {formatDay(data.player.first_date)} hasta{" "}
            {formatDay(data.player.last_date)} · responde el cuestionario el{" "}
            {formatNumber(data.player.wellness_adherence * 100, 0)} % de los días
          </p>
        </div>
        <div className="player-status">
          <AttentionBadge level={data.attention_level} />
          <span className={`condition-chip condition-${data.condition}`}>{data.condition_label}</span>
        </div>
        <nav className="anchor-nav" aria-label="Secciones de la página">
          {ANCHORS.map(([anchor, label]) => (
            <a key={anchor} href={`#${anchor}`}>
              {label}
            </a>
          ))}
        </nav>
      </section>

      {data.active_alert && (
        <Section title="Alerta vigente" description={`Fecha de consulta: ${formatDay(data.date)}`}>
          <AlertCard alert={data.active_alert} showPlayer={false} />
        </Section>
      )}

      <Section
        id="carga"
        title="Carga y exposición"
        description="Carga = esfuerzo percibido (RPE 1–10) × minutos de sesión, en unidades arbitrarias (UA)."
      >
        <div className="stat-row">
          <StatTile
            label="Carga últimos 7 días"
            value={`${formatNumber(data.load.load_7d.value, 0)} UA`}
            note={
              data.load.load_7d.usual != null
                ? `habitual ${formatNumber(data.load.load_7d.usual, 0)} UA`
                : "sin referencia suficiente"
            }
            tone={data.load.load_7d.status === "above" ? "attention" : "neutral"}
          />
          <StatTile label="Carga últimos 28 días" value={`${formatNumber(data.load.load_28d_sum, 0)} UA`} />
          <StatTile
            label="Sesiones en 7 días"
            value={formatNumber(data.load.sessions_7d, 0)}
            note={`${formatNumber(data.load.minutes_7d, 0)} minutos`}
          />
          <StatTile label="RPE medio 7 días" value={formatNumber(data.load.rpe_mean_7d)} note="escala 1–10" />
          <StatTile
            label="Carga reciente / habitual"
            value={formatNumber(data.load.acwr, 2)}
            note="media 7 días ÷ media 28 días"
          />
        </div>
        {!series.data ? (
          <ErrorState message={series.error} />
        ) : !hasLoad ? (
          <EmptyState title="Sin sesiones registradas en los últimos 4 meses" />
        ) : (
          <>
            <figure>
              <figcaption>
                Volumen · carga diaria y medias de 7 y 28 días (UA). Sombreado: episodio de molestias.
              </figcaption>
              <LoadChart points={points} />
            </figure>
            <figure>
              <figcaption>
                Carga semanal frente a su rango habitual (UA). Líneas discontinuas: zonas alta y muy
                alta de su equipo (referencia para planificar, no indican riesgo de lesión).
              </figcaption>
              <WeeklyLoadChart points={points} teamReference={series.data?.load_7d_team_reference} />
            </figure>
            <div className="chart-grid two">
              <figure>
                <figcaption>Exposición · minutos de sesión por día</figcaption>
                <BarSeries points={points} dataKey="session_minutes" name="Minutos" />
              </figure>
              <figure>
                <figcaption>Intensidad · RPE medio del día (1–10)</figcaption>
                <BarSeries points={points} dataKey="rpe_mean" name="RPE medio" decimals={1} domain={[0, 10]} />
              </figure>
            </div>
          </>
        )}
      </Section>

      <Section
        id="bienestar"
        title="Bienestar y recuperación"
        description="Cuestionario diario de la jugadora. En todas las escalas, más alto es mejor. La banda gris es su rango habitual."
      >
        <div className="reading-grid">
          {data.wellness.map((reading) => (
            <ReadingCard key={reading.metric} reading={reading} today={data.date} />
          ))}
        </div>
        {series.data && (
          <div className="chart-grid two">
            {data.wellness.map((reading) => (
              <figure key={reading.metric}>
                <figcaption>
                  {reading.label} · {reading.scale}
                </figcaption>
                <WellnessChart
                  points={points}
                  metric={reading.metric}
                  name={reading.label}
                  domain={SCALE_DOMAIN[reading.metric]}
                />
              </figure>
            ))}
          </div>
        )}
      </Section>

      <Section id="rendimiento" title="Rendimiento físico">
        <EmptyState title="No disponible en este dataset">
          SoccerMon (datos subjetivos) no incluye GPS, frecuencia cardiaca ni tests físicos (CMJ,
          fuerza, movilidad, asimetrías). La sección está preparada para cuando el club aporte
          estos datos; no se muestran valores inventados.
        </EmptyState>
      </Section>

      <Section id="estado" title="Estado, disponibilidad e incidencias">
        <div className="stat-row">
          <StatTile
            label="Estado reportado"
            value={data.condition_label}
            note={
              data.complaint_areas.length
                ? `${data.complaint_areas.join(", ")}${data.complaint_since ? ` · desde ${formatDay(data.complaint_since, false)}` : ""}`
                : undefined
            }
            tone={data.condition === "complaint_major" ? "priority" : data.condition === "no_issues" ? "normal" : "attention"}
          />
          <StatTile label="Episodios de molestias hasta la fecha" value={data.player.past_episodes} />
          <StatTile
            label="Días desde la última sesión"
            value={formatNumber(data.load.days_since_last_session, 0)}
          />
        </div>
        <EmptyState title="Disponibilidad oficial: no disponible en este dataset">
          El dataset no registra si la jugadora estaba Disponible, Modificada, Parcial, No
          disponible o en vuelta a la competición (RTP). Solo se muestra lo que ella reportó.
        </EmptyState>
      </Section>

      <Section
        id="timeline"
        title="Cronología"
        description="Últimos 60 días: entrenamientos, partidos, alertas y molestias."
      >
        {timeline.data ? <TimelineList events={timeline.data.events} /> : <ErrorState message={timeline.error} />}
      </Section>

      <Section id="lesiones" title="Histórico de molestias y lesiones" description={injuries.data?.note}>
        {!injuries.data ? (
          <ErrorState message={injuries.error} />
        ) : injuries.data.episodes.length === 0 ? (
          <EmptyState title="Sin molestias reportadas hasta esta fecha" />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Inicio</th>
                  <th>Último reporte</th>
                  <th className="num">Duración (días)</th>
                  <th className="num">Días con reporte</th>
                  <th>Zonas</th>
                  <th>Intensidad máxima</th>
                </tr>
              </thead>
              <tbody>
                {injuries.data.episodes.map((episode) => (
                  <tr key={episode.episode_id}>
                    <td>
                      {formatDay(episode.start_date)}
                      {!episode.onset_observed && (
                        <small className="muted block">inicio anterior al registro</small>
                      )}
                    </td>
                    <td>
                      {formatDay(episode.end_date)}
                      {episode.open_at_date && <small className="muted block">abierto en la fecha</small>}
                    </td>
                    <td className="num">{episode.duration_days}</td>
                    <td className="num">{episode.n_report_days}</td>
                    <td>{episode.body_areas.join(", ")}</td>
                    <td>
                      <span className={`severity severity-${episode.max_severity}`}>
                        Dolor {episode.severity_label}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section id="modelo" title="Model insights">
        {model.data ? <ModelInsightsSection insights={model.data} /> : <ErrorState message={model.error} />}
      </Section>
    </>
  );
}
