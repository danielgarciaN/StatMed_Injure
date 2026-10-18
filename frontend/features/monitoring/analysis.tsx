"use client";
import { useState } from "react";
import Link from "next/link";
import { PageHeading, SourceNote, Topbar } from "@/components/monitoring-ui";
import { latestDate, type Period, type PlayerHistory } from "@/lib/monitoring";
import type { Player, TeamOverview } from "@/types";
import { HistoryExplorer } from "./history-explorer";
import { AlertTable } from "./alerts";

export function Analysis({
  players,
  player,
  history,
  overview,
}: {
  players: Player[];
  player: Player;
  history: PlayerHistory;
  overview: TeamOverview;
}) {
  const [period, setPeriod] = useState<Period>("28");
  const [selected, setSelected] = useState(player.id);
  const end = latestDate(history, overview.as_of);
  return (
    <>
      <Topbar
        title="Análisis"
        date={end}
        period={period}
        onPeriod={setPeriod}
      />
      <div className="page-content">
        <PageHeading
          title="Análisis individual"
          description="Evolución, referencia personal y eventos en una misma lectura."
        />
        <SourceNote sources={overview.sources} date={end} />
        <form action="/analysis" className="panel analysis-picker">
          <label className="field-label">
            Jugador
            <select
              aria-label="Jugador"
              name="player"
              value={selected}
              onChange={(e) => setSelected(e.target.value)}
            >
              {players.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_name} · {p.position ?? "Sin posición"}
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
        <h2 className="analysis-player">{player.display_name}</h2>
        <HistoryExplorer history={history} end={end} period={period} />
        <section className="panel">
          <div className="section-heading">
            <div>
              <h2>Alertas históricas</h2>
              <p className="muted">Todos los registros del jugador.</p>
            </div>
          </div>
          <AlertTable
            alerts={history.alerts}
            names={{ [player.id]: player.display_name }}
          />
        </section>
        <p className="footnote">
          Temporada: desde el 1 de julio. Es una ventana de visualización; no
          una configuración oficial del club.
        </p>
      </div>
    </>
  );
}
