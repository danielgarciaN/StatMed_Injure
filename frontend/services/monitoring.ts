import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { apiGet, ApiError } from "@/lib/api";
import { demoAlerts } from "@/lib/attention-engine";
import { assignTeams, TEAM_COOKIE } from "@/lib/teams";
import type { PlayerHistory, Workspace } from "@/lib/monitoring";
import type {
  Alert,
  Availability,
  Injury,
  Player,
  SessionMetric,
  TeamOverview,
  Wellness,
} from "@/types";

async function allPages<T>(path: string): Promise<T[]> {
  const rows: T[] = [];
  for (let offset = 0; offset < 50_000; offset += 500) {
    const page = await apiGet<T[]>(
      `${path}${path.includes("?") ? "&" : "?"}limit=500&offset=${offset}`,
    );
    rows.push(...page);
    if (page.length < 500) return rows;
  }
  throw new Error("El histórico supera el límite de consulta.");
}
const rawOverview = cache(() => apiGet<TeamOverview>("/api/v1/team/overview"));
const rawPlayers = cache(() => allPages<Player>("/api/v1/players"));
export const getTeamContext = cache(async () => {
  const [overview, players, cookieStore] = await Promise.all([
    rawOverview(),
    rawPlayers(),
    cookies(),
  ]);
  const synthetic =
    overview.sources.length > 0 &&
    overview.sources.every((source) => source.kind === "synthetic");
  const assigned = assignTeams(players, synthetic);
  const selected =
    assigned.teams.find(
      (team) => team.id === cookieStore.get(TEAM_COOKIE)?.value && team.active,
    ) ?? assigned.teams[0];
  return { ...assigned, selected, synthetic };
});
export const getPlayers = cache(async () => {
  const context = await getTeamContext();
  return context.players.filter(
    (player) => player.team_id === context.selected.id,
  );
});
export const getPlayer = cache(async (id: string) => {
  const player = (await getPlayers()).find((item) => item.id === id);
  if (!player)
    throw new ApiError(
      404,
      "El jugador no pertenece a la plantilla seleccionada.",
    );
  return player;
});
export const getPlayerMetrics = cache(async (id: string) => {
  const player = await getPlayer(id);
  return (
    await allPages<SessionMetric>(
      `/api/v1/players/${encodeURIComponent(id)}/metrics`,
    )
  ).map((row) => ({ ...row, team_id: player.team_id }));
});
export const getPlayerWellness = cache(async (id: string) => {
  await getPlayer(id);
  return allPages<Wellness>(
    `/api/v1/players/${encodeURIComponent(id)}/wellness`,
  );
});
const getObservations = cache(async (id: string) => {
  const [metrics, wellness] = await Promise.all([
    getPlayerMetrics(id),
    getPlayerWellness(id),
  ]);
  return { metrics, wellness };
});
export const getPlayerAlerts = cache(async (id: string) => {
  const [player, history, context, overview] = await Promise.all([
    getPlayer(id),
    getObservations(id),
    getTeamContext(),
    rawOverview(),
  ]);
  return demoAlerts(player, history, overview.as_of, context.synthetic);
});
export const getAlerts = cache(async () => {
  const players = await getPlayers();
  const alerts: Alert[] = [];
  for (let offset = 0; offset < players.length; offset += 2)
    alerts.push(
      ...(
        await Promise.all(
          players
            .slice(offset, offset + 2)
            .map((player) => getPlayerAlerts(player.id)),
        )
      ).flat(),
    );
  return alerts;
});
export const getOverview = cache(async (): Promise<TeamOverview> => {
  const [overview, players, alerts] = await Promise.all([
    rawOverview(),
    getPlayers(),
    getAlerts(),
  ]);
  const ids = new Set(players.map((player) => player.id));
  return {
    ...overview,
    players: overview.players
      .filter((row) => ids.has(row.player_id))
      .map((row) => {
        const pending = alerts.filter(
          (alert) =>
            alert.player_id === row.player_id && alert.status === "pending",
        );
        return {
          ...row,
          active_alerts: pending.length,
          highest_alert_level: pending.length ? "low" : null,
          review_priority: null,
        };
      }),
  };
});
export const getPlayerHistory = cache(
  async (id: string): Promise<PlayerHistory> => {
    await getPlayer(id);
    const base = `/api/v1/players/${encodeURIComponent(id)}`;
    const [history, availability, injuries, alerts, historicalAlerts] =
      await Promise.all([
        getObservations(id),
        allPages<Availability>(`${base}/availability`),
        allPages<Injury>(`${base}/injuries`),
        getPlayerAlerts(id),
        allPages<Alert>(`${base}/alerts`),
      ]);
    return { ...history, availability, injuries, alerts, historicalAlerts };
  },
);
export const getWorkspace = cache(async (): Promise<Workspace> => {
  const [overview, players, alerts] = await Promise.all([
    getOverview(),
    getPlayers(),
    getAlerts(),
  ]);
  const history: Workspace["history"] = {};
  for (let offset = 0; offset < players.length; offset += 2)
    await Promise.all(
      players.slice(offset, offset + 2).map(async (player) => {
        history[player.id] = await getObservations(player.id);
      }),
    );
  return { overview, players, alerts, history };
});
