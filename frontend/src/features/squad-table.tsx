"use client";
/** Tabla de plantilla con búsqueda, filtro por nivel de atención y ordenación. */
import Link from "next/link";
import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { AttentionBadge, EmptyState, ReadingCell } from "@/components/ui";
import { ATTENTION_LABELS, formatDay, formatNumber } from "@/lib/format";
import { filterAndSortSquad, type SquadFilter, type SquadSort } from "@/lib/squad";
import type { PlayerSummary } from "@/types";

const FILTERS: { value: SquadFilter; label: string }[] = [
  { value: "all", label: "Todas" },
  { value: "priority", label: ATTENTION_LABELS.priority },
  { value: "attention", label: ATTENTION_LABELS.attention },
  { value: "normal", label: ATTENTION_LABELS.normal },
  { value: "no_data", label: ATTENTION_LABELS.no_data },
];
const SORTS: { value: SquadSort; label: string }[] = [
  { value: "priority", label: "Prioridad de revisión" },
  { value: "name", label: "Jugadora" },
  { value: "load", label: "Carga semanal (mayor primero)" },
  { value: "wellness", label: "Bienestar (peor primero)" },
];

export function SquadTable({ players }: { players: PlayerSummary[] }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<SquadFilter>("all");
  const [sort, setSort] = useState<SquadSort>("priority");
  const rows = useMemo(
    () => filterAndSortSquad(players, query, filter, sort),
    [players, query, filter, sort],
  );

  return (
    <>
      <div className="toolbar">
        <label className="search">
          <Search size={16} aria-hidden />
          <span className="sr-only">Buscar jugadora</span>
          <input
            type="search"
            placeholder="Buscar jugadora (p. ej. A07)"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <div className="segmented" role="group" aria-label="Filtrar por nivel de atención">
          {FILTERS.map((item) => (
            <button
              key={item.value}
              type="button"
              aria-pressed={filter === item.value}
              onClick={() => setFilter(item.value)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <label className="sort">
          Ordenar por
          <select value={sort} onChange={(event) => setSort(event.target.value as SquadSort)}>
            {SORTS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {rows.length === 0 ? (
        <EmptyState title="Ninguna jugadora coincide con el filtro" />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Jugadora</th>
                <th>Prioridad</th>
                <th>Estado reportado</th>
                <th className="num">Carga 7 días (UA)</th>
                <th className="num">Fatiga</th>
                <th className="num">Disposición</th>
                <th className="num">Bienestar (1–5)</th>
                <th>Alertas vigentes</th>
                <th>Último cuestionario</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((player) => (
                <tr key={player.player_id}>
                  <td>
                    <Link
                      className="player-link"
                      href={`/analysis?player=${encodeURIComponent(player.player_id)}`}
                    >
                      {player.player_name}
                    </Link>
                  </td>
                  <td>
                    <AttentionBadge level={player.attention_level} />
                  </td>
                  <td>
                    {player.condition === "no_issues" ? (
                      <span className="muted">Sin incidencias</span>
                    ) : (
                      <span className="condition">
                        {player.condition_label}
                        {player.complaint_areas.length > 0 && (
                          <small>
                            {player.complaint_areas.join(", ")}
                            {player.complaint_since &&
                              ` · desde ${formatDay(player.complaint_since, false)}`}
                          </small>
                        )}
                      </span>
                    )}
                  </td>
                  <td className="num">
                    <ReadingCell reading={player.load} />
                  </td>
                  <td className="num">
                    <ReadingCell reading={player.fatigue} />
                  </td>
                  <td className="num">
                    <ReadingCell reading={player.readiness} />
                  </td>
                  <td className="num">
                    {player.wellness_score === null || player.wellness_score === undefined ? (
                      <span className="muted">Sin dato</span>
                    ) : (
                      <span className="reading-cell">
                        <strong>{formatNumber(player.wellness_score)}</strong>
                        <small>habitual {formatNumber(player.wellness_score_usual)}</small>
                      </span>
                    )}
                  </td>
                  <td>
                    {player.alert_title ? (
                      <span className="alert-summary">{player.alert_title}</span>
                    ) : (
                      <span className="muted">Ninguna</span>
                    )}
                  </td>
                  <td>
                    {player.last_report_date ? (
                      <>
                        {formatDay(player.last_report_date, false)}
                        <small className="muted block">{player.reports_last_7d} de 7 días</small>
                      </>
                    ) : (
                      <span className="muted">Sin respuestas</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
