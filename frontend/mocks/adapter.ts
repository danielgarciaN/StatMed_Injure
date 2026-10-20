import type { AnalysisExtras, Player, TeamOverview } from "../types/index";
import catalog from "./catalog.json" with { type: "json" };

/** Opt-in by exact fixture source and ID; never supplements club or mixed data. */
export function demoExtras(
  player: Player,
  sources: TeamOverview["sources"],
): AnalysisExtras | undefined {
  if (
    !sources.length ||
    !sources.every(
      (source) => source.kind === "synthetic" && source.id === catalog.sourceId,
    )
  )
    return undefined;
  const record =
    catalog.players[player.external_id as keyof typeof catalog.players];
  if (
    !record ||
    record.id !== player.id ||
    player.source_id !== catalog.sourceId
  )
    return undefined;
  return record.extras as AnalysisExtras;
}
