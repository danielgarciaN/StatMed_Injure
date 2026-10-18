"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Search, ArrowUpRight } from "lucide-react";
import {
  AttentionBadge,
  Delta,
  EmptyState,
  PageHeading,
  PlayerAvatar,
  SourceNote,
  StatusBadge,
  Topbar,
} from "@/components/monitoring-ui";
import {
  format,
  prioritize,
  roster,
  scaleLabel,
  unavailable,
  workspaceDate,
  type RosterPlayer,
  type Workspace,
} from "@/lib/monitoring";

export function PlayerRow({ player }: { player: RosterPlayer }) {
  const router = useRouter();
  return (
    <tr
      className="clickable-row"
      onClick={(event) => {
        if (!(event.target as HTMLElement).closest("a,button"))
          router.push(`/players/${player.player_id}`);
      }}
    >
      <td>
        <div className="player-cell">
          <PlayerAvatar name={player.display_name} photo={player.photo_url} />
          <div>
            <Link href={`/players/${player.player_id}`} prefetch={false}>
              {player.display_name}
            </Link>
            <small>{player.position ?? "Sin posición"}</small>
          </div>
        </div>
      </td>
      <td>{player.position ?? "—"}</td>
      <td>
        <StatusBadge status={player.availability} />
        <small className="cell-note">
          {player.availability_date ?? "Sin fecha"}
        </small>
      </td>
      <td>
        <strong className="tabular">{format(player.load.value)}</strong>
        <span className="unit"> AU</span>
        <small className="cell-note">
          {player.load.days}/7 días registrados
        </small>
      </td>
      <td>
        <Delta value={player.load.change} />
        <small className="cell-note">vs 7 días previos</small>
      </td>
      <td title={scaleLabel(player.history.wellness)}>
        {format(player.fatigueMetric.value)}
      </td>
      <td title={scaleLabel(player.history.wellness)}>
        {format(player.wellnessMetric.value)}
      </td>
      <td title={scaleLabel(player.history.wellness)}>
        {format(player.sorenessMetric.value)}
      </td>
      <td>
        <span
          className={`alert-count ${player.active_alerts ? "has-alerts" : ""}`}
        >
          {player.active_alerts}
        </span>
      </td>
      <td>
        <AttentionBadge level={player.attention} />
      </td>
      <td>
        <Link
          className="icon-link"
          href={`/players/${player.player_id}`}
          prefetch={false}
          aria-label={`Ver perfil de ${player.display_name}`}
        >
          <ArrowUpRight size={16} />
        </Link>
      </td>
    </tr>
  );
}
export function PlayerTable({ workspace }: { workspace: Workspace }) {
  const [query, setQuery] = useState("");
  const [position, setPosition] = useState("all");
  const [availability, setAvailability] = useState("all");
  const [level, setLevel] = useState("all");
  const [tab, setTab] = useState("all");
  const [order, setOrder] = useState("priority");
  const all = useMemo(() => prioritize(roster(workspace)), [workspace]);
  const matchesTab = (player: RosterPlayer, filter: string) =>
    filter === "all" ||
    (filter === "unavailable"
      ? unavailable(player.availability)
      : player.attention === filter);
  const filtered = all.filter(
    (player) =>
      player.display_name
        .toLocaleLowerCase("es")
        .includes(query.trim().toLocaleLowerCase("es")) &&
      (position === "all" || player.position === position) &&
      (availability === "all" || player.availability === availability) &&
      (level === "all" || player.attention === level) &&
      matchesTab(player, tab),
  );
  if (order !== "priority")
    filtered.sort((a, b) => {
      const av =
        order === "load"
          ? a.load.value
          : order === "fatigue"
            ? a.fatigueMetric.value
            : a.wellnessMetric.value;
      const bv =
        order === "load"
          ? b.load.value
          : order === "fatigue"
            ? b.fatigueMetric.value
            : b.wellnessMetric.value;
      if (av == null) return bv == null ? 0 : 1;
      if (bv == null) return -1;
      return order === "wellness" ? av - bv : bv - av;
    });
  const reset = () => {
    setQuery("");
    setPosition("all");
    setAvailability("all");
    setLevel("all");
    setTab("all");
    setOrder("priority");
  };
  return (
    <>
      <Topbar title="Plantilla" date={workspaceDate(workspace)} />
      <div className="page-content">
        <PageHeading
          title="Plantilla"
          description="Una lectura rápida. Cada jugador, con su contexto."
        >
          <span className="roster-total">
            {all.length}
            <small>jugadores</small>
          </span>
        </PageHeading>
        <SourceNote
          sources={workspace.overview.sources}
          date={workspaceDate(workspace)}
        />
        <section className="panel roster-panel">
          <div className="tabs" role="group" aria-label="Estado de jugadores">
            {[
              ["all", "Todos"],
              ["normal", "Normal"],
              ["attention", "Atención"],
              ["high", "Alta"],
              ["unavailable", "No disponibles"],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setTab(key)}
                aria-pressed={tab === key}
                className={tab === key ? "active" : ""}
              >
                {label}
                <span>
                  {all.filter((player) => matchesTab(player, key)).length}
                </span>
              </button>
            ))}
          </div>
          <div className="table-filters">
            <label className="search-field">
              <Search size={17} />
              <input
                type="search"
                aria-label="Buscar jugador"
                placeholder="Buscar jugador…"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
            <label className="field-label">
              Posición
              <select
                aria-label="Posición"
                value={position}
                onChange={(e) => setPosition(e.target.value)}
              >
                <option value="all">Todas las posiciones</option>
                {[
                  ...new Set(
                    all
                      .map((p) => p.position)
                      .filter((p): p is string => Boolean(p)),
                  ),
                ]
                  .sort()
                  .map((pos) => (
                    <option key={pos}>{pos}</option>
                  ))}
              </select>
            </label>
            <label className="field-label">
              Disponibilidad
              <select
                aria-label="Disponibilidad"
                value={availability}
                onChange={(e) => setAvailability(e.target.value)}
              >
                <option value="all">Todas</option>
                <option value="available">Disponible</option>
                <option value="modified">Modificado</option>
                <option value="partial">Parcial</option>
                <option value="unavailable">No disponible</option>
                <option value="injured">Lesionado</option>
              </select>
            </label>
            <label className="field-label">
              Nivel de atención
              <select
                aria-label="Nivel de atención"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
              >
                <option value="all">Todos</option>
                <option value="normal">Normal</option>
                <option value="attention">Atención</option>
                <option value="high">Alta</option>
                <option value="unknown">Sin datos</option>
              </select>
            </label>
            <label className="field-label">
              Ordenar por
              <select
                aria-label="Ordenar por"
                value={order}
                onChange={(e) => setOrder(e.target.value)}
              >
                <option value="priority">Prioridad</option>
                <option value="load">Carga ↓</option>
                <option value="fatigue">Fatiga ↓</option>
                <option value="wellness">Wellness ↑</option>
              </select>
            </label>
          </div>
          {filtered.length ? (
            <div className="table-scroll">
              <table className="roster-table">
                <caption className="sr-only">Estado de la plantilla</caption>
                <thead>
                  <tr>
                    {[
                      "Jugador",
                      "Posición",
                      "Disponibilidad",
                      "Carga 7d",
                      "Cambio de carga",
                      "Fatiga",
                      "Wellness",
                      "Molestias",
                      "Alertas",
                      "Nivel atención",
                      "",
                    ].map((heading, index) => (
                      <th key={index}>{heading}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((player) => (
                    <PlayerRow key={player.player_id} player={player} />
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              title={
                all.length
                  ? "Ningún jugador coincide con los filtros."
                  : "Todavía no hay jugadores en la plantilla."
              }
            />
          )}
          <div className="table-footer">
            <span aria-live="polite">
              {filtered.length} de {all.length} jugadores
            </span>
            <button className="text-button" onClick={reset}>
              Limpiar filtros
            </button>
          </div>
        </section>
        <p className="footnote">
          Normal = sin alertas pendientes; no implica ausencia de riesgo. Carga:
          suma registrada de 7 días. La comparación requiere ambos periodos
          completos. Fatiga, wellness y molestias conservan su escala de origen.
        </p>
        <p className="footnote">
          Escalas:{" "}
          {[
            ...new Set(
              all.map((player) => scaleLabel(player.history.wellness)),
            ),
          ].join(" · ")}
          . «—» significa dato ausente.
        </p>
      </div>
    </>
  );
}
