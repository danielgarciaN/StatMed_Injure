"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import {
  ArrowUpRight,
  Users,
  Activity,
  CircleAlert,
  UserRoundMinus,
} from "lucide-react";
import {
  AttentionBadge,
  ContextNote,
  EmptyState,
  MetricCard,
  PageHeading,
  PlayerAvatar,
  SectionHeading,
  SourceNote,
  Sparkline,
  StatusBadge,
  Topbar,
} from "@/components/monitoring-ui";
import { TimeSeriesChart } from "@/components/time-series-chart";
import {
  dateLabel,
  format,
  mean,
  prioritize,
  roster,
  scaleLabel,
  series,
  unavailable,
  workspaceDate,
  type MetricKey,
  type Period,
  type Workspace,
} from "@/lib/monitoring";

export function Dashboard({ workspace }: { workspace: Workspace }) {
  const [period, setPeriod] = useState<Period>("7");
  const [metric, setMetric] = useState<MetricKey>("session_rpe");
  const end = workspaceDate(workspace);
  const players = useMemo(() => prioritize(roster(workspace)), [workspace]);
  const available = players.filter(
    (p) => p.availability === "available",
  ).length;
  const high = players.filter((p) => p.attention === "high").length;
  const review = players.filter((p) => p.attention === "attention").length;
  const notAvailable = players.filter((p) =>
    unavailable(p.availability),
  ).length;
  const priority = players.filter((p) => p.active_alerts > 0).slice(0, 6);
  const histories = players.map((player) =>
    series(player.history, metric, end, period),
  );
  const mixedScale =
    metric !== "session_rpe" &&
    new Set(players.flatMap((p) => p.history.wellness.map((w) => w.scale_name)))
      .size > 1;
  const chart = mixedScale
    ? []
    : (histories[0] ?? []).map((point, i) => ({
        ...point,
        value: mean(histories.map((history) => history[i].value)),
        baseline: mean(histories.map((history) => history[i].baseline)),
        range: null,
        observations: histories.filter((history) => history[i].value != null)
          .length,
      }));
  const wellnessValues = players.map((p) => p.wellnessMetric.value);
  const wellnessMixed =
    new Set(players.flatMap((p) => p.history.wellness.map((w) => w.scale_name)))
      .size > 1;
  const availability = players.length
    ? (available / players.length) * 100
    : null;
  return (
    <>
      <Topbar
        title="Dashboard"
        date={end}
        period={period}
        onPeriod={setPeriod}
      />
      <div className="page-content">
        <PageHeading
          title="Estado de la plantilla"
          description="Quién requiere atención, qué ha cambiado y desde cuándo."
        >
          <Link href="/players" className="button secondary" prefetch={false}>
            Ver plantilla <ArrowUpRight size={16} />
          </Link>
        </PageHeading>
        <SourceNote sources={workspace.overview.sources} date={end} />
        <div className="metrics-grid dashboard-kpis">
          {[
            {
              label: "Disponibles",
              value: available,
              tone: "normal",
              note: "Disponibilidad completa",
              icon: Users,
            },
            {
              label: "Atención",
              value: review,
              tone: "attention",
              note: "Con alertas medias o bajas",
              icon: Activity,
            },
            {
              label: "Alertas altas",
              value: high,
              tone: "high",
              note: "Jugadores que requieren revisión",
              icon: CircleAlert,
            },
            {
              label: "No disponibles",
              value: notAvailable,
              tone: "neutral",
              note: "No disponibles o lesionados",
              icon: UserRoundMinus,
            },
          ].map(({ icon: Icon, ...card }) => (
            <MetricCard key={card.label} {...card} unit={`/ ${players.length}`}>
              <Icon className="metric-icon" size={19} aria-hidden />
            </MetricCard>
          ))}
        </div>
        <div className="dashboard-primary">
          <section className="panel">
            <SectionHeading
              title="Jugadores que requieren atención"
              subtitle="Cambios recientes que conviene revisar."
            >
              <Link href="/alerts" className="text-link" prefetch={false}>
                Ver alertas <ArrowUpRight size={15} />
              </Link>
            </SectionHeading>
            {priority.length ? (
              <div className="priority-list">
                {priority.map((player) => (
                  <Link
                    href={`/players/${player.player_id}`}
                    key={player.player_id}
                    className="priority-row"
                    prefetch={false}
                  >
                    <div className="player-cell">
                      <PlayerAvatar
                        name={player.display_name}
                        photo={player.photo_url}
                      />
                      <div>
                        <strong>{player.display_name}</strong>
                        <small>{player.position ?? "Sin posición"}</small>
                        <StatusBadge status={player.availability} />
                      </div>
                    </div>
                    <div className="priority-reason">
                      <strong>
                        {player.alerts[0]?.metric || "Cambios a revisar"}
                      </strong>
                      <p>{player.alerts[0]?.reason}</p>
                      <small>
                        Carga 7d · {format(player.load.value)} AU · Fatiga{" "}
                        {format(player.fatigueMetric.value)}
                      </small>
                    </div>
                    <Sparkline
                      values={series(
                        player.history,
                        "session_rpe",
                        end,
                        period,
                      ).map((p) => p.value)}
                      label={`Carga de ${player.display_name}`}
                    />
                    <AttentionBadge level={player.attention} />
                    <ArrowUpRight size={17} />
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState
                title="No existen alertas activas."
                detail="Consulta la plantilla para revisar sus registros."
              />
            )}
            <p className="panel-footer">
              Las señales ayudan a organizar la revisión; no son un diagnóstico.
            </p>
          </section>
          <section className="panel squad-panel">
            <SectionHeading title="Mapa de plantilla" />
            <div className="squad-total">
              {players.length}
              <span>jugadores</span>
            </div>
            <div className="squad-grid">
              {players.map((player) => (
                <Link
                  href={`/players/${player.player_id}`}
                  prefetch={false}
                  key={player.player_id}
                  className={`squad-tile ${player.attention}`}
                  aria-label={`${player.display_name}: ${player.attention === "high" ? "atención alta" : player.attention === "attention" ? "atención" : player.attention === "unknown" ? "sin datos" : "sin alertas"}`}
                  title={player.display_name}
                >
                  {player.display_name}
                </Link>
              ))}
            </div>
            <div className="squad-key">
              <span>
                <i className="dot normal" />
                Sin alertas{" "}
                <b>{players.filter((p) => p.attention === "normal").length}</b>
              </span>
              <span>
                <i className="dot attention" />
                Atención <b>{review}</b>
              </span>
              <span>
                <i className="dot high" />
                Alta <b>{high}</b>
              </span>
              <span>
                <i className="dot neutral" />
                Sin datos{" "}
                <b>{players.filter((p) => p.attention === "unknown").length}</b>
              </span>
            </div>
            <p className="footnote">
              Disponibilidad y atención son dimensiones distintas; los
              contadores pueden solaparse.
            </p>
          </section>
        </div>
        <SectionHeading
          title="Resumen de plantilla"
          subtitle={`Tendencias hasta el ${dateLabel(end)}. Media de jugadores con registros, sin rellenar ausencias.`}
        />
        <div className="dashboard-secondary">
          <section className="panel trend-panel">
            <div className="section-heading">
              <div>
                <h3>Tendencia del equipo</h3>
                <p className="muted">
                  {metric === "session_rpe"
                    ? "Carga diaria media · AU"
                    : metric === "fatigue"
                      ? "Fatiga · escala de origen"
                      : "Bienestar · escala del cuestionario"}
                </p>
              </div>
              <label className="field-label">
                Métrica de plantilla
                <select
                  aria-label="Métrica de plantilla"
                  value={metric}
                  onChange={(e) => setMetric(e.target.value as MetricKey)}
                >
                  <option value="session_rpe">Carga</option>
                  <option value="fatigue">Fatiga</option>
                  <option value="wellness_score">Wellness</option>
                </select>
              </label>
            </div>
            <TimeSeriesChart
              data={chart}
              label="Media de plantilla"
              unit={metric === "session_rpe" ? "AU" : ""}
              description={
                mixedScale
                  ? "No se combinan cuestionarios con escalas diferentes."
                  : "Línea gris: valores habituales de los jugadores con datos. La cobertura puede cambiar entre días; consulta el detalle individual."
              }
            />
          </section>
          <section className="panel team-summary">
            <h3>Bienestar y disponibilidad</h3>
            <MetricCard
              label="Carga media 7d"
              value={mean(players.map((p) => p.load.value))}
              unit="AU"
              note={`${players.filter((p) => p.load.value != null).length}/${players.length} jugadores con carga registrada`}
            />
            <MetricCard
              label="Bienestar medio"
              value={wellnessMixed ? null : mean(wellnessValues)}
              note={
                wellnessMixed
                  ? "Escalas distintas; no se agregan"
                  : `${wellnessValues.filter((v) => v != null).length}/${players.length} jugadores con puntuación`
              }
            />
            <div className="summary-row">
              <span>Fatiga media</span>
              <strong>
                {format(
                  wellnessMixed
                    ? null
                    : mean(players.map((p) => p.fatigueMetric.value)),
                )}
              </strong>
              <small>
                {wellnessMixed
                  ? "Escalas distintas; no se agregan"
                  : `${players.filter((p) => p.fatigueMetric.value != null).length}/${players.length} jugadores · último registro de cada jugador`}
              </small>
            </div>
            <div className="summary-row">
              <span>Registros de molestias</span>
              <strong>
                {players.filter((p) => p.sorenessMetric.value != null).length} /{" "}
                {players.length}
              </strong>
              <small>
                No se clasifica «con molestias» sin un umbral validado de la
                fuente.
              </small>
            </div>
            <div className="summary-row">
              <span>Disponibilidad</span>
              <strong>{format(availability)} %</strong>
              <progress
                aria-label="Disponibilidad de la plantilla"
                max={100}
                value={availability ?? 0}
              />
              <small>
                {available} de {players.length} jugadores disponibles
              </small>
            </div>
          </section>
        </div>
        <p className="footnote">
          {[
            ...new Set(players.map((p) => scaleLabel(p.history.wellness))),
          ].join(" · ")}
          . Los valores ausentes se muestran como «—».
        </p>
        <ContextNote />
      </div>
    </>
  );
}
