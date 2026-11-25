/**
 * Análisis — perfil del jugador (núcleo del producto), una página con scroll continuo.
 *
 * Títulos y etiquetas son estáticos; todo lo que dice algo del jugador llega de la API.
 * Dos sistemas separados visualmente:
 *   Seguimiento diario  -> monitorización estadística (se compara consigo mismo)
 *   Modelo              -> salida de ML, solo si existe un modelo aprobado
 */
import Link from "next/link";
import { AlertList } from "@/components/alerts";
import {
  BarSeries,
  LoadChart,
  WeeklyLoadChart,
  WellnessChart,
} from "@/components/charts";
import {
  ConditionChip,
  Fact,
  FollowUpBadge,
  PlayerAvatar,
  PositionPitch,
} from "@/components/player";
import {
  EmptyState,
  ErrorState,
  PageTitle,
  ReadingCard,
  Section,
  StatTile,
} from "@/components/ui";
import { FollowUpSummaryBlock } from "@/features/follow-up-summary";
import { LoadMetrics } from "@/features/load-metrics";
import {
  ModelStatusBadge,
  PredictionPanel,
  PredictionSummary,
} from "@/features/model-insights";
import { PredictionHistoryChart } from "@/components/charts";
import { PlayerPicker } from "@/features/player-picker";
import { TimelineList } from "@/features/timeline";
import { api, safely, type SeriesPeriod } from "@/lib/api";
import {
  formatDay,
  formatNumber,
  metricDecimals,
  metricUnit,
  readingSummary,
  readingTone,
} from "@/lib/format";
import { dateForTeam } from "@/lib/predictions";
import { getSession } from "@/lib/session";
import type { MetricReading, PredictionHistory } from "@/types";

export const metadata = { title: "Análisis" };

const TIMELINE_DAYS = 60;
const PERIODS: { value: SeriesPeriod; label: string }[] = [
  { value: "7d", label: "7 días" },
  { value: "28d", label: "28 días" },
  { value: "3m", label: "3 meses" },
  { value: "season", label: "Temporada" },
];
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
  ["summary-title", "Resumen"],
  ["destacadas", "Destacadas"],
  ["rendimiento", "GPS"],
  ["carga", "Carga"],
  ["bienestar", "Bienestar"],
  ["estado", "Estado"],
  ["timeline", "Cronología"],
  ["lesiones", "Molestias"],
  ["recuperacion", "Recuperación"],
  ["disposicion", "Disposición"],
  ["modelo", "Lesión (ML)"],
];

/** Histórico: dos frases a la vista; la metodología, detrás de "Ver metodología". */
function HistoryBlock({ history }: { history: PredictionHistory }) {
  return (
    <>
      {history.explanation && (
        <p className="history-lead">
          {history.explanation.what} {history.explanation.event}
        </p>
      )}
      <PredictionHistoryChart history={history} />
      {history.explanation && (
        <details className="model-details">
          <summary>Ver metodología</summary>
          <ul className="history-guide">
            <li>{history.explanation.y_axis}</li>
            <li>{history.explanation.percentile}</li>
            <li>{history.explanation.horizon}</li>
            {history.method_note && <li>{history.method_note}</li>}
          </ul>
        </details>
      )}
    </>
  );
}

export default async function AnalysisPage({
  searchParams,
}: {
  searchParams: Promise<{ player?: string; periodo?: string }>;
}) {
  const [{ player: requested, periodo }, session] = await Promise.all([
    searchParams,
    getSession(),
  ]);
  const period = (PERIODS.find((item) => item.value === periodo)?.value ??
    "3m") as SeriesPeriod;
  let day = session.date;
  let squad = await safely(api.squad(session.team.team_id, day));
  if (!squad.data) return <ErrorState message={squad.error} />;
  // Enlace a un jugador de otro equipo (p. ej. desde Predicciones): se abre su equipo, y
  // en la fecha por defecto de ESE equipo si el usuario no ha elegido otra.
  if (
    requested &&
    !squad.data.players.some((item) => item.player_id === requested)
  ) {
    const other = await safely(api.player(requested));
    const team = session.teams.find(
      (item) => item.team_id === other.data?.player.team_id,
    );
    if (team) {
      const theirDay = dateForTeam(team, session);
      const theirs = await safely(api.squad(team.team_id, theirDay));
      if (theirs.data) {
        squad = theirs;
        day = theirDay;
      }
    }
  }
  const players = squad.data?.players ?? [];
  const selected =
    players.find((item) => item.player_id === requested) ?? players[0];

  if (!selected)
    return (
      <>
        <PageTitle title="Análisis" question={formatDay(day)} />
        <EmptyState title="No hay jugadores con datos en esta fecha" />
      </>
    );

  const id = selected.player_id;
  const [
    profile,
    series,
    timeline,
    injuries,
    prediction,
    recovery,
    recoveryHistory,
    readiness,
    readinessHistory,
  ] = await Promise.all([
    safely(api.player(id, day)),
    safely(api.series(id, day, period)),
    safely(api.timeline(id, day, TIMELINE_DAYS)),
    safely(api.injuries(id, day)),
    safely(api.prediction(id, day, "injury")),
    safely(api.prediction(id, day, "recovery")),
    safely(api.predictionHistory(id, day, "recovery", 90)),
    safely(api.prediction(id, day, "readiness")),
    safely(api.predictionHistory(id, day, "readiness", 90)),
  ]);
  if (!profile.data) return <ErrorState message={profile.error} />;
  const { data } = profile;
  const { player } = data;
  const points = series.data?.points ?? [];
  const hasLoad = points.some((point) => point.n_sessions > 0);
  const readings: Record<string, MetricReading> = {
    load_7d_sum: data.load.load_7d,
    ...Object.fromEntries(
      data.wellness.map((reading) => [reading.metric, reading]),
    ),
  };
  const periodLink = (value: SeriesPeriod) =>
    `/analysis?player=${encodeURIComponent(id)}&periodo=${value}`;
  const periodPicker = (
    <nav className="segmented" aria-label="Periodo de las gráficas">
      {PERIODS.map((item) => (
        <Link
          key={item.value}
          href={periodLink(item.value)}
          aria-current={item.value === period ? "true" : undefined}
        >
          {item.label}
        </Link>
      ))}
    </nav>
  );

  return (
    <>
      <PageTitle title="Análisis" question={formatDay(data.date)}>
        <PlayerPicker players={players} selected={id} />
      </PageTitle>

      {/* ---------- Ficha del jugador ---------- */}
      <section className="profile-header">
        <PlayerAvatar
          name={player.player_name}
          photoUrl={player.photo_url}
          size="lg"
        />
        <div className="profile-identity">
          <h2>
            {player.player_name}
            {player.shirt_number != null && (
              <span className="shirt">#{player.shirt_number}</span>
            )}
          </h2>
          <dl className="facts">
            <Fact label="Equipo">{player.team_name}</Fact>
            <Fact label="Posición">{player.position_label}</Fact>
            <Fact label="Edad">
              {player.age != null ? `${player.age} años` : null}
            </Fact>
            <Fact label="Altura">
              {player.height_cm != null
                ? `${formatNumber(player.height_cm, 0)} cm`
                : null}
            </Fact>
            <Fact label="Peso">
              {player.weight_kg != null
                ? `${formatNumber(player.weight_kg, 1)} kg`
                : null}
            </Fact>
            <Fact label="Pierna">{player.dominant_foot_label}</Fact>
            <Fact label="Última sesión">
              {player.last_session_date
                ? formatDay(player.last_session_date)
                : null}
            </Fact>
            <Fact label="Última actualización">
              {player.last_update_date
                ? formatDay(player.last_update_date)
                : null}
            </Fact>
            <Fact label="Cuestionario">
              {data.questionnaire
                ? `${data.questionnaire.completed} de ${data.questionnaire.expected} días`
                : null}
            </Fact>
          </dl>
        </div>
        <div className="profile-status">
          <div>
            <span className="status-label">Estado</span>
            <ConditionChip
              condition={data.condition}
              label={data.condition_label}
            />
            {data.complaint_areas.length > 0 && (
              <small className="muted block">
                {data.complaint_areas.join(", ")}
                {data.complaint_since &&
                  ` · desde ${formatDay(data.complaint_since, false)}`}
              </small>
            )}
          </div>
          <div>
            <span className="status-label">Seguimiento</span>
            <FollowUpBadge level={data.attention_level} />
          </div>
        </div>
        <PositionPitch
          position={player.position}
          label={player.position_label}
        />
        <nav className="anchor-nav" aria-label="Secciones de la página">
          {ANCHORS.map(([anchor, label]) => (
            <a key={anchor} href={`#${anchor}`}>
              {label}
            </a>
          ))}
        </nav>
      </section>

      {/* ---------- Resumen del seguimiento: < 30 s (generado desde datos) ---------- */}
      {data.summary && <FollowUpSummaryBlock summary={data.summary} />}

      {/* ---------- Tres capas, lado a lado (nunca se mezclan) ---------- */}
      <section
        className="dual-status three"
        aria-label="Seguimiento, recuperación prevista y modelo de lesión"
      >
        <article className="dual-card">
          <span className="source-chip">
            1 · Seguimiento actual · estadística
          </span>
          <h3>¿Qué está pasando?</h3>
          <div className="dual-value">
            <FollowUpBadge level={data.attention_level} />
            {data.active_alert && (
              <span className="muted">{data.active_alert.title}</span>
            )}
          </div>
          <a className="text-link" href="#seguimiento">
            Ver seguimiento
          </a>
        </article>
        <article className="dual-card model">
          <span className="source-chip model">
            2 · Recuperación prevista · ML
          </span>
          <h3>¿Cómo puede responder mañana?</h3>
          {recovery.data ? (
            <PredictionSummary prediction={recovery.data} />
          ) : (
            <ErrorState message={recovery.error} />
          )}
          <a className="text-link" href="#recuperacion">
            Ver recuperación
          </a>
        </article>
        <article className="dual-card model">
          <span className="source-chip model">3 · Modelo de lesión · ML</span>
          <h3>¿Patrón asociado a lesión próxima?</h3>
          {prediction.data ? (
            <PredictionSummary prediction={prediction.data} />
          ) : (
            <ErrorState message={prediction.error} />
          )}
          <a className="text-link" href="#modelo">
            Ver modelo de lesión
          </a>
        </article>
      </section>

      <h2 className="area-title" id="seguimiento">
        Seguimiento diario{" "}
        <span className="source-chip">Monitorización estadística</span>
      </h2>

      {data.active_alert && (
        <Section title="Alerta vigente">
          <AlertList alerts={[data.active_alert]} showPlayer={false} />
        </Section>
      )}

      {/* ---------- Métricas destacadas (perfil de seguimiento) ---------- */}
      <Section
        id="destacadas"
        title="Métricas destacadas"
        description={
          data.monitoring_profile.source === "default"
            ? "Perfil de seguimiento por defecto"
            : "Perfil de seguimiento configurado por el staff"
        }
        help={`Qué métricas se destacan para este jugador. Referencia individual: últimas ${data.monitoring_profile.reference_window_days} jornadas del propio jugador. El staff podrá configurarlo por jugador.`}
      >
        <div className="highlight-row">
          {data.monitoring_profile.priority_metrics.map(({ metric, label }) => {
            const reading = readings[metric];
            if (!reading) return null;
            const decimals = metricDecimals(metric);
            return (
              <article
                key={metric}
                className={`highlight tone-${readingTone(reading)}`}
              >
                <span className="highlight-label">{label}</span>
                <strong>
                  {formatNumber(reading.value, decimals)}
                  {reading.value != null && metricUnit(metric)}
                </strong>
                <span className="highlight-usual">
                  {reading.usual != null
                    ? `habitual ${formatNumber(reading.usual, decimals)}`
                    : ""}
                </span>
                <span className="highlight-status">
                  {readingSummary(reading)}
                </span>
              </article>
            );
          })}
        </div>
      </Section>

      <Section
        id="carga"
        title="Carga y exposición"
        help="Carga = esfuerzo percibido (RPE 1–10) × minutos de sesión, en unidades arbitrarias (UA). Un día sin registro NO cuenta como 0: la carga es desconocida y se indica cuántos días tienen dato. Cada métrica tiene su definición en el icono de información."
        actions={periodPicker}
      >
        {data.load.load_7d.state_label && (
          <p className={`load-state tone-text-${data.load.load_7d.tone}`}>
            {data.load.load_7d.state_label}
          </p>
        )}
        <LoadMetrics load={data.load} />
        <div className="stat-row">
          <StatTile
            label="Sesiones registradas 7 días"
            value={formatNumber(data.load.sessions_7d, 0)}
            note={`${formatNumber(data.load.minutes_7d, 0)} minutos`}
          />
          <StatTile
            label="RPE medio 7 días"
            value={formatNumber(data.load.rpe_mean_7d)}
          />
          <StatTile label="Hoy" value={data.load.day_state_label ?? "—"} />
        </div>
        {!series.data ? (
          <ErrorState message={series.error} />
        ) : !hasLoad ? (
          <EmptyState title="Sin sesiones registradas en este periodo" />
        ) : (
          <>
            <figure>
              <figcaption>
                Volumen · carga diaria y medias de 7 y 28 días (UA)
              </figcaption>
              <LoadChart points={points} />
            </figure>
            <figure>
              <figcaption>
                Carga semanal frente a su rango habitual (UA) · líneas: zonas
                alta y muy alta del equipo
              </figcaption>
              <WeeklyLoadChart
                points={points}
                teamReference={series.data.load_7d_team_reference}
              />
            </figure>
            <div className="chart-grid two">
              <figure>
                <figcaption>Exposición · minutos por día</figcaption>
                <BarSeries
                  points={points}
                  dataKey="session_minutes"
                  name="Minutos"
                />
              </figure>
              <figure>
                <figcaption>Intensidad · RPE medio del día (1–10)</figcaption>
                <BarSeries
                  points={points}
                  dataKey="rpe_mean"
                  name="RPE medio"
                  decimals={1}
                  domain={[0, 10]}
                />
              </figure>
            </div>
          </>
        )}
      </Section>

      <Section
        id="bienestar"
        title="Bienestar y recuperación"
        help="Cuestionario diario. En todas las escalas, más alto = mejor estado (5 = sin dolor, 5 = muy fresco, 5 = relajado). Verde = mejor que lo habitual, ámbar = peor, sin color = estable. La banda gris es su rango habitual (sus 28 días previos con respuesta, sin días de molestia)."
        actions={periodPicker}
      >
        <div className="reading-grid">
          {data.wellness.map((reading) => (
            <ReadingCard
              key={reading.metric}
              reading={reading}
              today={data.date}
            />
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

      <Section
        id="rendimiento"
        title="Carga externa (GPS)"
        help="Datos STATSports agregados por día: distancia (velocidad × tiempo a 10 Hz), alta velocidad ≥ 18 km/h, sprint ≥ 22,5 km/h, aceleraciones y deceleraciones > 2 m/s². Tests físicos (CMJ, fuerza): sin datos en esta fuente."
        actions={periodPicker}
      >
        {!data.load.gps ? (
          <EmptyState title="Sin registros GPS en este periodo" />
        ) : (
          <>
            <div className="stat-row">
              <StatTile
                label="Distancia 7 días"
                value={`${formatNumber((data.load.gps.distance_7d_sum ?? 0) / 1000, 1)} km`}
                note={`${formatNumber(data.load.gps.gps_days_7d, 0)} sesiones con GPS`}
              />
              <StatTile
                label="Alta velocidad 7 días"
                value={`${formatNumber(data.load.gps.hsr_7d_sum, 0)} m`}
              />
              <StatTile
                label="Sprint 7 días"
                value={`${formatNumber(data.load.gps.sprint_7d_sum, 0)} m`}
              />
              <StatTile
                label="Acel. + decel. 7 días"
                value={formatNumber(data.load.gps.accdec_7d_sum, 0)}
              />
              <StatTile
                label="Velocidad máx. 28 días"
                value={`${formatNumber(data.load.gps.max_speed_28d, 1)} km/h`}
              />
            </div>
            {points.some((point) => point.total_distance_m != null) && (
              <div className="chart-grid two">
                <figure>
                  <figcaption>Distancia por día (m)</figcaption>
                  <BarSeries
                    points={points}
                    dataKey="total_distance_m"
                    name="Distancia"
                  />
                </figure>
                <figure>
                  <figcaption>Alta velocidad por día (m, ≥ 18 km/h)</figcaption>
                  <BarSeries
                    points={points}
                    dataKey="hsr_distance_m"
                    name="Alta velocidad"
                  />
                </figure>
              </div>
            )}
          </>
        )}
      </Section>

      <Section id="estado" title="Estado e incidencias">
        <div className="stat-row">
          <StatTile
            label="Estado reportado"
            value={data.condition_label}
            tone={
              data.condition === "complaint_major"
                ? "priority"
                : data.condition === "no_issues"
                  ? "normal"
                  : "attention"
            }
          />
          <StatTile
            label="Episodios de molestias"
            value={player.past_episodes}
          />
          <StatTile
            label="Días desde la última sesión"
            value={formatNumber(data.load.days_since_last_session, 0)}
          />
        </div>
        <EmptyState title="Disponibilidad médica y RTP: no registradas en esta fuente">
          La disposición para entrenar es una respuesta subjetiva del jugador:
          no indica disponibilidad médica ni lesión. Sin dato del club, la
          disponibilidad se muestra como desconocida.
        </EmptyState>
      </Section>

      <Section id="timeline" title={`Cronología · ${TIMELINE_DAYS} días`}>
        {timeline.data ? (
          <TimelineList events={timeline.data.events} />
        ) : (
          <ErrorState message={timeline.error} />
        )}
      </Section>

      <Section
        id="lesiones"
        title="Histórico de molestias"
        help={injuries.data?.note}
      >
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
                  <th>Antes del inicio</th>
                </tr>
              </thead>
              <tbody>
                {injuries.data.episodes.map((episode) => (
                  <tr key={episode.episode_id}>
                    <td>
                      {formatDay(episode.start_date)}
                      {!episode.onset_observed && (
                        <small className="muted block">
                          inicio anterior al registro
                        </small>
                      )}
                    </td>
                    <td>
                      {formatDay(episode.end_date)}
                      {episode.open_at_date && (
                        <small className="muted block">
                          abierto en la fecha
                        </small>
                      )}
                    </td>
                    <td className="num">{episode.duration_days}</td>
                    <td className="num">{episode.n_report_days}</td>
                    <td>{episode.body_areas.join(", ")}</td>
                    <td>
                      <span
                        className={`severity severity-${episode.max_severity}`}
                      >
                        Dolor {episode.severity_label}
                      </span>
                    </td>
                    <td>
                      <Link
                        className="text-link"
                        href={`/analysis/backtest?player=${encodeURIComponent(id)}&episode=${encodeURIComponent(episode.episode_id)}`}
                      >
                        ¿Qué veía el sistema?
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* ---------- Recuperación prevista (ML, separada) ---------- */}
      <h2 className="area-title" id="recuperacion">
        Recuperación prevista{" "}
        <span className="source-chip model">Machine Learning</span>
        {recovery.data && <ModelStatusBadge prediction={recovery.data} />}
      </h2>
      <Section title={recovery.data?.target ?? "Mañana"}>
        {recovery.data ? (
          <PredictionPanel prediction={recovery.data} />
        ) : (
          <ErrorState message={recovery.error} />
        )}
      </Section>
      {recoveryHistory.data?.available && (
        <Section title="Histórico de predicción · 90 días">
          <HistoryBlock history={recoveryHistory.data} />
        </Section>
      )}

      {/* ---------- Disposición prevista (ML con GPS, separada) ---------- */}
      <h2 className="area-title" id="disposicion">
        Disposición prevista{" "}
        <span className="source-chip model">Machine Learning</span>
        {readiness.data && <ModelStatusBadge prediction={readiness.data} />}
      </h2>
      <Section title={readiness.data?.target ?? "Mañana"}>
        {readiness.data ? (
          <PredictionPanel prediction={readiness.data} />
        ) : (
          <ErrorState message={readiness.error} />
        )}
      </Section>
      {readinessHistory.data?.available && (
        <Section title="Histórico de predicción · 90 días">
          <HistoryBlock history={readinessHistory.data} />
        </Section>
      )}

      {/* ---------- Modelo de lesión (ML, separado) ---------- */}
      <h2 className="area-title" id="modelo">
        Modelo de lesión{" "}
        <span className="source-chip model">Machine Learning</span>
        {prediction.data && <ModelStatusBadge prediction={prediction.data} />}
      </h2>
      <Section title="Riesgo de inicio de molestias · 7 días">
        {prediction.data ? (
          <PredictionPanel prediction={prediction.data} />
        ) : (
          <ErrorState message={prediction.error} />
        )}
      </Section>
      <p className="stat-note">
        El experimento completo del modelo de lesión está en{" "}
        <Link className="text-link" href="/predictions">
          Predicciones
        </Link>
        .
      </p>
    </>
  );
}
