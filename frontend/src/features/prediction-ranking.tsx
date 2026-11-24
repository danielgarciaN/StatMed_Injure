/**
 * Ranking de un modelo APROBADO para un equipo y fecha: qué jugadores merecen atención
 * según el modelo, ordenados por prioridad predictiva (nivel y percentil). Cada fila enlaza
 * al perfil. El percentil se explica en una frase y nunca se presenta como probabilidad.
 */
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { PlayerAvatar } from "@/components/player";
import { InfoTip } from "@/components/player";
import { EmptyState } from "@/components/ui";
import { percentileSentence } from "@/lib/predictions";
import type { PredictionRanking, RankingRow } from "@/types";

const LEVEL_TONE: Record<RankingRow["level"], string> = {
  elevated: "priority",
  moderate: "attention",
  low: "normal",
  insufficient_data: "no_data",
};

export function RankingTable({
  ranking,
  rows,
}: {
  ranking: PredictionRanking;
  rows: RankingRow[];
}) {
  if (!ranking.available)
    return (
      <EmptyState title={ranking.status_label}>{ranking.reason}</EmptyState>
    );
  if (rows.length === 0)
    return (
      <EmptyState
        title={
          ranking.rows.length === 0
            ? "Sin estimaciones para esta fecha"
            : "Ningún jugador con estos filtros"
        }
      >
        {ranking.model_type === "readiness"
          ? "Este modelo solo estima días con cuestionario y sesión GPS (no hay GPS en enero ni en diciembre de 2021)."
          : "El modelo necesita el cuestionario de hoy para estimar mañana."}
      </EmptyState>
    );
  return (
    <EmptyState title="Ningún jugador con estos filtros">
      {ranking.model_type === "readiness"
        ? "Este modelo solo estima días con cuestionario y sesión GPS."
        : "El modelo necesita el cuestionario de hoy para estimar mañana."}
    </EmptyState>
  );
  return (
    <div className="table-wrap">
      <table className="table ranking">
        <thead>
          <tr>
            <th>Jugador</th>
            <th>Resultado</th>
            <th className="num">
              Percentil
              <InfoTip text="Percentil 94 = la estimación está entre el 6 % de valores más elevados que produjo el modelo durante su validación. No significa un 94 % de probabilidad." />
            </th>
            <th>Cobertura</th>
            <th>Factores principales</th>
            <th aria-label="Ver jugador" />
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.player_id}>
              <td>
                <span className="ranking-player">
                  <PlayerAvatar
                    name={row.player_name}
                    photoUrl={row.photo_url}
                    size="sm"
                  />
                  <span>
                    <strong>{row.player_name}</strong>
                    <small className="muted block">{row.team_name}</small>
                  </span>
                </span>
              </td>
              <td>
                <span className={`badge badge-${LEVEL_TONE[row.level]}`}>
                  <span className="dot" aria-hidden />
                  {row.level_label}
                </span>
              </td>
              <td
                className="num"
                title={percentileSentence(row.percentile) ?? undefined}
              >
                {row.level === "insufficient_data" || row.percentile == null
                  ? "—"
                  : `P${row.percentile}`}
              </td>
              <td>{row.data_coverage_label ?? "—"}</td>
              <td>
                {row.level === "insufficient_data" ? (
                  <span className="muted">
                    Datos insuficientes para explicar
                  </span>
                ) : (
                  <ul className="ranking-factors">
                    {row.factors.map((factor) => (
                      <li key={factor.label}>
                        <span
                          className={
                            factor.direction === "up"
                              ? "factor-up"
                              : "factor-down"
                          }
                          aria-hidden
                        >
                          {factor.direction === "up" ? "↑" : "↓"}
                        </span>{" "}
                        {factor.label}
                        {factor.value_text && (
                          <span className="muted"> · {factor.value_text}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </td>
              <td>
                <Link
                  className="text-link nowrap"
                  href={`/analysis?player=${encodeURIComponent(row.player_id)}`}
                >
                  Ver jugador <ChevronRight size={14} aria-hidden />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
