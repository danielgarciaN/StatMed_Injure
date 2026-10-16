import { apiGet } from "@/lib/api";
import type {
  Alert,
  Availability,
  Injury,
  Player,
  SessionMetric,
  TeamOverview,
  Wellness,
} from "@/types";

export const getOverview = () => apiGet<TeamOverview>("/api/v1/team/overview");
export const getPlayers = () => apiGet<Player[]>("/api/v1/players?limit=500");
export const getAlerts = () => apiGet<Alert[]>("/api/v1/alerts?limit=500");
export const getPlayer = (id: string) =>
  apiGet<Player>(`/api/v1/players/${encodeURIComponent(id)}`);
export async function getPlayerHistory(id: string) {
  const base = `/api/v1/players/${encodeURIComponent(id)}`;
  const [metrics, wellness, availability, injuries, alerts] = await Promise.all(
    [
      apiGet<SessionMetric[]>(`${base}/metrics`),
      apiGet<Wellness[]>(`${base}/wellness`),
      apiGet<Availability[]>(`${base}/availability`),
      apiGet<Injury[]>(`${base}/injuries`),
      apiGet<Alert[]>(`${base}/alerts`),
    ],
  );
  return { metrics, wellness, availability, injuries, alerts };
}
