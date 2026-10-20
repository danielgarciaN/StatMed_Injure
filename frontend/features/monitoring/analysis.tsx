"use client";
import { useState } from "react";
import Link from "next/link";
import { PageHeading, SourceNote, Topbar } from "@/components/monitoring-ui";
import { latestDate, type Period, type PlayerHistory } from "@/lib/monitoring";
import type { AnalysisExtras, Player, TeamOverview } from "@/types";
import {
  PlayerHeader,
  LoadExposureSection,
  WellnessRecoverySection,
  PhysicalPerformanceSection,
  AvailabilityIncidentsSection,
  PlayerTimeline,
  InjuryHistory,
  ModelInsights,
} from "./longitudinal-sections";

export function Analysis({
  players,
  player,
  history,
  overview,
  extras,
}: {
  players: Player[];
  player: Player;
  history: PlayerHistory;
  overview: TeamOverview;
  extras?: AnalysisExtras;
}) {
  const [period, setPeriod] = useState<Period>("28");
  const [selected, setSelected] = useState(player.id);
  const end = [
    latestDate(history, overview.as_of),
    ...history.availability.map((row) => row.date),
  ]
    .sort()
    .at(-1)!;
  const sectionProps = { history, end, period, extras };
  return (
    <>
      <Topbar
        title="Análisis"
        date={end}
        period={period}
        onPeriod={setPeriod}
      />
      <div className="page-content longitudinal-page">
        <PageHeading
          title="Evolución del jugador"
          description="La historia del jugador. Carga, respuesta y contexto en una misma lectura."
        />
        <SourceNote sources={overview.sources} date={end} />
        <form action="/analysis" className="analysis-picker">
          <label className="field-label">
            Jugador
            <select
              aria-label="Jugador"
              name="player"
              value={selected}
              onChange={(event) => setSelected(event.target.value)}
            >
              {players.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.display_name} · {item.position ?? "Sin posición"}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" className="button">
            Analizar jugador
          </button>
          <Link
            href={`/players/${player.id}`}
            prefetch={false}
            className="text-link"
          >
            Ver perfil de {player.display_name}
          </Link>
        </form>
        <PlayerHeader {...sectionProps} player={player} />
        <nav className="analysis-anchors" aria-label="Secciones del análisis">
          {[
            ["load", "Carga"],
            ["wellness", "Bienestar"],
            ["performance", "Rendimiento"],
            ["availability", "Disponibilidad"],
            ["timeline", "Acontecimientos"],
            ["injuries", "Lesiones"],
            ["model", "Análisis futuro"],
          ].map(([id, label]) => (
            <a href={`#${id}`} key={id}>
              {label}
            </a>
          ))}
        </nav>
        <LoadExposureSection {...sectionProps} />
        <WellnessRecoverySection {...sectionProps} />
        <PhysicalPerformanceSection {...sectionProps} />
        <AvailabilityIncidentsSection {...sectionProps} />
        <PlayerTimeline {...sectionProps} player={player} />
        <InjuryHistory history={history} />
        <ModelInsights />
      </div>
    </>
  );
}
