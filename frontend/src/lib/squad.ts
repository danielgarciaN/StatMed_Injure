/** Lógica de la tabla de plantilla (pura, con tests): buscar, filtrar y ordenar. */
import type { AttentionLevel, PlayerSummary } from "../types/index.ts";

export type SquadFilter = "all" | AttentionLevel;
export type SquadSort = "priority" | "name" | "load" | "wellness";

const ATTENTION_ORDER: Record<AttentionLevel, number> = {
  priority: 0,
  attention: 1,
  no_data: 2,
  normal: 3,
};

/** Los valores sin dato van siempre al final, sea cual sea el sentido del orden. */
function compareNullable(
  a: number | null | undefined,
  b: number | null | undefined,
  direction: 1 | -1,
): number {
  const missingA = a === null || a === undefined;
  const missingB = b === null || b === undefined;
  if (missingA || missingB) return Number(missingA) - Number(missingB);
  return (a - b) * direction;
}

export function filterAndSortSquad(
  players: PlayerSummary[],
  query: string,
  filter: SquadFilter,
  sort: SquadSort,
): PlayerSummary[] {
  const text = query.trim().toLowerCase();
  const rows = players.filter(
    (player) =>
      (filter === "all" || player.attention_level === filter) &&
      (text === "" ||
        player.player_name.toLowerCase().includes(text) ||
        player.player_code.toLowerCase().includes(text)),
  );
  const byName = (a: PlayerSummary, b: PlayerSummary) =>
    a.player_code.localeCompare(b.player_code);
  return rows.sort((a, b) => {
    switch (sort) {
      case "name":
        return byName(a, b);
      case "load":
        return compareNullable(a.load.value, b.load.value, -1) || byName(a, b);
      case "wellness":
        return compareNullable(a.wellness_score, b.wellness_score, 1) || byName(a, b);
      default:
        return (
          ATTENTION_ORDER[a.attention_level] - ATTENTION_ORDER[b.attention_level] ||
          b.active_alerts - a.active_alerts ||
          byName(a, b)
        );
    }
  });
}
