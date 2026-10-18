import "server-only";
import { cache } from "react";
import { apiGet } from "@/lib/api";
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
export const getOverview = cache(() =>
  apiGet<TeamOverview>("/api/v1/team/overview"),
);
export const getPlayers = cache(() => allPages<Player>("/api/v1/players"));
export const getAlerts = cache(() => allPages<Alert>("/api/v1/alerts"));
export const getPlayer = cache((id: string) =>
  apiGet<Player>(`/api/v1/players/${encodeURIComponent(id)}`),
);
export const getPlayerMetrics = cache((id: string) =>
  allPages<SessionMetric>(`/api/v1/players/${encodeURIComponent(id)}/metrics`),
);
export const getPlayerWellness = cache((id: string) =>
  allPages<Wellness>(`/api/v1/players/${encodeURIComponent(id)}/wellness`),
);
export const getPlayerAlerts = cache((id: string) =>
  allPages<Alert>(`/api/v1/players/${encodeURIComponent(id)}/alerts`),
);
export const getPlayerHistory = cache(
  async (id: string): Promise<PlayerHistory> => {
    const base = `/api/v1/players/${encodeURIComponent(id)}`;
    const [metrics, wellness, availability, injuries, alerts] =
      await Promise.all([
        getPlayerMetrics(id),
        getPlayerWellness(id),
        allPages<Availability>(`${base}/availability`),
        allPages<Injury>(`${base}/injuries`),
        getPlayerAlerts(id),
      ]);
    return { metrics, wellness, availability, injuries, alerts };
  },
);

export const getWorkspace = cache(async (): Promise<Workspace> => {
  const [overview, players, alerts] = await Promise.all([
    getOverview(),
    getPlayers(),
    getAlerts(),
  ]);
  const ids = overview.players.map((player) => player.player_id);
  const history: Workspace["history"] = {};
  // At most four historical requests at once; never expose credentials to the browser.
  for (let offset = 0; offset < ids.length; offset += 2) {
    await Promise.all(
      ids.slice(offset, offset + 2).map(async (id) => {
        const [metrics, wellness] = await Promise.all([
          getPlayerMetrics(id),
          getPlayerWellness(id),
        ]);
        history[id] = { metrics, wellness };
      }),
    );
  }
  return { overview, players, alerts, history };
});
