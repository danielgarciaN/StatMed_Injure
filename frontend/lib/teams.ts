import catalog from "../mocks/catalog.json" with { type: "json" };
import type { Player, Team } from "../types/index";

export const TEAM_COOKIE = "statmed-team";
export const DEMO_TEAMS: Team[] = [
  {
    id: "demo-a",
    name: "Juvenil A",
    category: "Juvenil",
    season: "Demo",
    active: true,
    demo: true,
  },
  {
    id: "demo-b",
    name: "Juvenil B",
    category: "Juvenil",
    season: "Demo",
    active: true,
    demo: true,
  },
  {
    id: "demo-first",
    name: "Primer Equipo",
    category: "Senior",
    season: "Demo",
    active: true,
    demo: true,
  },
  {
    id: "demo-reserve",
    name: "Espanyol B",
    category: "Filial",
    season: "Demo",
    active: true,
    demo: true,
  },
  {
    id: "demo-cadet",
    name: "Cadete A",
    category: "Cadete",
    season: "Demo",
    active: true,
    demo: true,
  },
];
const assignments: Record<string, string> = {
  P001: "demo-a",
  P002: "demo-a",
  P003: "demo-a",
  P004: "demo-a",
  P005: "demo-a",
  P006: "demo-a",
  P007: "demo-b",
  P008: "demo-b",
  P009: "demo-b",
  P010: "demo-b",
  P011: "demo-b",
  P012: "demo-b",
};
export function assignTeams(
  players: Player[],
  synthetic: boolean,
): { teams: Team[]; players: Player[] } {
  const mapped = players.map((player) => ({
    ...player,
    team_id: synthetic
      ? player.source_id === catalog.sourceId
        ? (catalog.players[player.external_id as keyof typeof catalog.players]
            ?.team ?? "unassigned")
        : (assignments[player.external_id] ?? "unassigned")
      : "unassigned",
  }));
  const teams = synthetic ? [...DEMO_TEAMS] : [];
  if (!synthetic || mapped.some((player) => player.team_id === "unassigned"))
    teams.push({
      id: "unassigned",
      name: "Plantilla sin asignar",
      category: null,
      season: null,
      active: true,
      demo: false,
    });
  return { teams, players: mapped };
}
