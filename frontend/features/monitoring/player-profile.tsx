"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import {
  AttentionBadge,
  EmptyState,
  MetricCard,
  PlayerAvatar,
  SectionHeading,
  SourceNote,
  Sparkline,
  StatusBadge,
  Topbar,
} from "@/components/monitoring-ui";
import {
  ageAt,
  attention,
  availabilityLabel,
  currentMetric,
  dateLabel,
  format,
  latestDate,
  METRICS,
  scaleLabel,
  series,
  signed,
  sortAlerts,
  workload,
  type MetricKey,
  type Period,
  type PlayerHistory,
} from "@/lib/monitoring";
import type { Player, SessionMetric, TeamOverview } from "@/types";
import { AlertCard } from "./alerts";
import { HistoryExplorer } from "./history-explorer";

function PersonalMetric({
  history,
  metric,
  end,
}: {
  history: PlayerHistory;
  metric: MetricKey;
  end: string;
}) {
  const current = currentMetric(history, metric, end);
  return (
    <MetricCard
      label={METRICS[metric].label}
      value={current.value}
      unit={METRICS[metric].unit}
      help={METRICS[metric].help}
      baseline={
        current.baseline == null
          ? "Valor habitual no disponible"
          : `Media personal ${format(current.baseline)}`
      }
      change={
        current.delta == null
          ? undefined
          : `${signed(current.delta)} vs habitual`
      }
      note={
        current.date
          ? `Último registro · ${dateLabel(current.date)} · Tendencia ${current.trend == null ? "—" : current.trend > 0 ? "↑" : current.trend < 0 ? "↓" : "→"} (3 registros)`
          : "Sin registros"
      }
    />
  );
}
export function PlayerProfile({
  player,
  history,
  overview,
}: {
  player: Player;
  history: PlayerHistory;
  overview: TeamOverview;
}) {
  const [period, setPeriod] = useState<Period>("28");
  const end = [
    latestDate(history, overview.as_of),
    ...history.availability.map((row) => row.date),
  ]
    .sort()
    .at(-1)!;
  const available = [...history.availability]
    .sort((a, b) => a.date.localeCompare(b.date))
    .at(-1);
  const level = attention(
    history.alerts,
    Boolean(history.metrics.length || history.wellness.length || available),
  );
  const pending = sortAlerts(
    history.alerts.filter((a) => a.status === "pending"),
  );
  const load7 = workload(history, end, 7),
    load28 = workload(history, end, 28);
  const lastMetric = [...history.metrics]
    .sort((a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id))
    .at(-1);
  const performance: {
    key: keyof SessionMetric;
    label: string;
    unit: string;
    help: string;
  }[] = [
    {
      key: "minutes",
      label: "Minutos",
      unit: "min",
      help: "Tiempo de la última sesión registrada.",
    },
    {
      key: "rpe",
      label: "RPE",
      unit: "",
      help: "Percepción de esfuerzo según la escala de origen.",
    },
    {
      key: "session_rpe",
      label: "Carga de sesión (sRPE)",
      unit: "AU",
      help: "Duración × percepción del esfuerzo de la sesión.",
    },
    {
      key: "total_distance",
      label: "Distancia total",
      unit: "m",
      help: "Distancia de la sesión.",
    },
    {
      key: "high_speed_distance",
      label: "Carrera a alta velocidad (HSR)",
      unit: "m",
      help: "Distancia a alta velocidad; umbral de la fuente.",
    },
    {
      key: "sprint_distance",
      label: "Distancia sprint",
      unit: "m",
      help: "Distancia de sprint; umbral de la fuente.",
    },
    {
      key: "sprint_count",
      label: "Sprints",
      unit: "",
      help: "Número de sprints registrado.",
    },
    {
      key: "max_speed",
      label: "Velocidad máxima",
      unit: "",
      help: "Unidad no indicada en el registro.",
    },
    {
      key: "accelerations",
      label: "Aceleraciones",
      unit: "",
      help: "Conteo según el protocolo de origen.",
    },
    {
      key: "decelerations",
      label: "Deceleraciones",
      unit: "",
      help: "Conteo según el protocolo de origen.",
    },
  ];
  const age = ageAt(player.birth_date, end);
  const birth =
    age != null
      ? `${age} años`
      : player.birth_year
        ? `Nac. ${player.birth_year}`
        : "Edad no disponible";
  return (
    <>
      <Topbar
        title="Perfil de jugador"
        date={end}
        period={period}
        onPeriod={setPeriod}
      />
      <div className="page-content">
        <Link href="/players" className="back-link" prefetch={false}>
          <ArrowLeft size={15} />
          Volver a plantilla
        </Link>
        <SourceNote sources={overview.sources} date={end} />
        <section className="profile-header panel">
          <div className="profile-identity">
            <PlayerAvatar
              name={player.display_name}
              photo={player.photo_url}
              large
            />
            <div>
              <p className="eyebrow">
                {player.position ?? "SIN POSICIÓN"} · {player.external_id}
              </p>
              <h1>{player.display_name}</h1>
              <div className="profile-facts">
                <span>{birth}</span>
                <span>
                  {player.height_cm
                    ? `${format(player.height_cm)} cm`
                    : "Altura —"}
                </span>
                <span>
                  {player.weight_kg
                    ? `${format(player.weight_kg)} kg`
                    : "Peso —"}
                </span>
                <span>Pierna {player.dominant_foot ?? "—"}</span>
                <span>Última sesión: {lastMetric?.date ?? "Sin registro"}</span>
                <span>
                  Última revisión:{" "}
                  {(history.historicalAlerts ?? [])
                    .map((a) => a.reviewed_at)
                    .filter(Boolean)
                    .sort()
                    .at(-1)
                    ?.slice(0, 10) ?? "Sin registro"}
                </span>
              </div>
            </div>
          </div>
          <div className="preventive-indicator">
            <StatusBadge status={available?.status} />
            <span className="eyebrow">NIVEL DE ATENCIÓN</span>
            <AttentionBadge level={level} />
            <div className={`attention-track ${level}`} aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
            <p>
              {pending.length
                ? `${pending.length} ${pending.length === 1 ? "cambio pendiente" : "cambios pendientes"} de revisión`
                : "Sin alertas pendientes registradas"}
            </p>
            <small>Apoyo al seguimiento del jugador</small>
          </div>
        </section>
        <div className="metrics-grid profile-metrics">
          <MetricCard
            label="Carga últimos 7 días (AU)"
            value={load7.value}
            unit="AU"
            baseline={
              load7.baseline == null
                ? "Comparación no disponible"
                : `7d previos · ${format(load7.baseline)} AU`
            }
            change={
              load7.change == null ? undefined : `${signed(load7.change)} %`
            }
            note={`${load7.days}/7 días con registros`}
            help={METRICS.session_rpe.help}
          />
          <MetricCard
            label="Carga 28d"
            value={load28.value}
            unit="AU"
            baseline={
              load28.baseline == null
                ? "Comparación no disponible"
                : `28d previos · ${format(load28.baseline)} AU`
            }
            change={
              load28.change == null ? undefined : `${signed(load28.change)} %`
            }
            note={`${load28.days}/28 días con registros`}
          />
          <PersonalMetric history={history} metric="fatigue" end={end} />
          <PersonalMetric history={history} metric="wellness_score" end={end} />
          <PersonalMetric
            history={history}
            metric="muscle_soreness"
            end={end}
          />
          <MetricCard
            label="Estado actual"
            value={available ? availabilityLabel[available.status] : null}
            note={
              available
                ? `Registro del ${dateLabel(available.date)}`
                : "Sin registro"
            }
          />
        </div>
        <p className="footnote">
          {scaleLabel(history.wellness)}. Las referencias usan únicamente
          registros anteriores de la misma escala; las ventanas incompletas se
          indican expresamente.
        </p>
        <HistoryExplorer history={history} end={end} period={period} />
        <section className="panel factors">
          <SectionHeading
            title="Factores de atención"
            subtitle="Cambios respecto a sus registros habituales, pendientes de valoración del staff."
          />
          {pending.length ? (
            <div className="factor-list">
              {pending.slice(0, 6).map((alert) => (
                <a
                  href={`#alert-${alert.id}`}
                  key={alert.id}
                  className="factor"
                >
                  <AttentionBadge
                    level={alert.severity === "high" ? "high" : "attention"}
                  />
                  <div>
                    <strong>{alert.metric ?? "Cambios a revisar"}</strong>
                    <p>{alert.reason}</p>
                  </div>
                  {alert.current_value != null && (
                    <b>{format(alert.current_value)}</b>
                  )}
                  <ArrowUpRight size={16} />
                </a>
              ))}
            </div>
          ) : (
            <EmptyState title="No hay factores de atención registrados." />
          )}
        </section>
        <section>
          <SectionHeading
            title="Carga y rendimiento"
            subtitle={
              lastMetric
                ? `Última sesión registrada · ${dateLabel(lastMetric.date)}. Se ocultan las métricas ausentes.`
                : "Sin sesiones registradas."
            }
          />
          <div className="metrics-grid performance-metrics">
            {performance
              .filter(
                (item) =>
                  lastMetric && typeof lastMetric[item.key] === "number",
              )
              .map((item) => (
                <MetricCard
                  key={item.key}
                  label={item.label}
                  value={lastMetric![item.key] as number}
                  unit={item.unit}
                  help={item.help}
                />
              ))}
          </div>
          {!lastMetric && <EmptyState />}
        </section>
        <section>
          <SectionHeading
            title="Bienestar"
            subtitle={`${scaleLabel(history.wellness)} · últimas observaciones y referencia individual.`}
          />
          {!history.wellness.length ? (
            <EmptyState title="No hay datos de wellness." />
          ) : (
            <div className="metrics-grid wellness-grid">
              {(
                [
                  "fatigue",
                  "sleep_quality",
                  "muscle_soreness",
                  "stress",
                  "recovery",
                  "wellness_score",
                ] as MetricKey[]
              )
                .filter(
                  (metric) => currentMetric(history, metric, end).value != null,
                )
                .map((metric) => {
                  const current = currentMetric(history, metric, end);
                  return (
                    <MetricCard
                      key={metric}
                      label={METRICS[metric].label}
                      value={current.value}
                      help={METRICS[metric].help}
                      baseline={`Media personal · ${format(current.baseline)}`}
                      change={
                        current.delta == null
                          ? undefined
                          : `${signed(current.delta)} vs media`
                      }
                      note={
                        current.trend == null
                          ? "Sin tendencia suficiente"
                          : `${signed(current.trend)} entre los últimos 3 registros`
                      }
                    >
                      <Sparkline
                        values={series(history, metric, end, period).map(
                          (p) => p.value,
                        )}
                        label={`Tendencia de ${METRICS[metric].label}`}
                      />
                    </MetricCard>
                  );
                })}
            </div>
          )}
        </section>
        <section className="panel">
          <SectionHeading title="Histórico de lesiones" />
          {!history.injuries.length ? (
            <EmptyState title="No hay lesiones registradas." />
          ) : (
            <ul className="injury-list">
              {history.injuries.map((injury) => (
                <li key={injury.id}>
                  <strong>{injury.body_area ?? "Zona no especificada"}</strong>
                  <span>{injury.injury_type ?? "Tipo no especificado"}</span>
                  <span>
                    {dateLabel(injury.start_date)} —{" "}
                    {injury.end_date
                      ? dateLabel(injury.end_date)
                      : "Sin fecha de fin"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section id="alerts">
          <SectionHeading
            title="Alertas del jugador"
            subtitle="Histórico completo de señales registradas."
          />
          {history.alerts.length ? (
            sortAlerts(history.alerts).map((alert) => (
              <AlertCard key={alert.id} alert={alert} />
            ))
          ) : (
            <EmptyState title="No existen alertas activas." />
          )}
        </section>
      </div>
    </>
  );
}
