/**
 * Cliente tipado de la API. Solo se ejecuta en el servidor de Next.js: el navegador
 * nunca ve la URL del backend ni el token. El frontend no sabe de dónde vienen los
 * datos (Supabase, ficheros...): solo conoce este contrato.
 */
import "server-only";
import { mockGet, USE_MOCKS } from "@/mocks";
import type {
  Alert,
  AlertActionIn,
  PredictionsOverview,
  PredictionRanking,
  AlertList,
  Dashboard,
  InjuryHistory,
  Meta,
  ModelInsights,
  Backtest,
  PlayerPrediction,
  PredictionHistory,
  PlayerProfile,
  PlayerSeries,
  Squad,
  Team,
  Timeline,
} from "@/types";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function baseUrl(): string {
  const base =
    // En Vercel, el servicio backend se inyecta como BACKEND_INTERNAL_URL.
    process.env.BACKEND_INTERNAL_URL ??
    process.env.API_BASE_URL ??
    (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");
  if (!base) throw new ApiError(503, "API no configurada (falta API_BASE_URL)");
  return base.replace(/\/+$/, "");
}

async function get<T>(
  path: string,
  params: Record<string, string | number | undefined> = {},
): Promise<T> {
  if (USE_MOCKS) return mockGet<T>(path);
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params))
    if (value !== undefined && value !== "") query.set(key, String(value));
  const url = `${baseUrl()}/api/v1${path}${query.size ? `?${query}` : ""}`;
  const token = process.env.API_ACCESS_TOKEN;
  let response: Response;
  try {
    response = await fetch(url, {
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
  } catch {
    throw new ApiError(503, "No se pudo conectar con la API");
  }
  if (!response.ok)
    throw new ApiError(
      response.status,
      response.status === 404
        ? "No encontrado"
        : "La API no pudo devolver los datos",
    );
  return (await response.json()) as T;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  if (USE_MOCKS) throw new ApiError(503, "Modo demostración: no se guardan cambios");
  const token = process.env.API_ACCESS_TOKEN;
  let response: Response;
  try {
    response = await fetch(`${baseUrl()}/api/v1${path}`, {
      method: "POST",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError(503, "No se pudo conectar con la API");
  }
  if (!response.ok) throw new ApiError(response.status, "La API no pudo guardar los datos");
  return (await response.json()) as T;
}

export const api = {
  teams: () => get<Team[]>("/teams"),
  dashboard: (team: string, date?: string) =>
    get<Dashboard>(`/teams/${team}/dashboard`, { date }),
  squad: (team: string, date?: string) =>
    get<Squad>(`/teams/${team}/squad`, { date }),
  alerts: (team: string, date?: string, days = 14) =>
    get<AlertList>(`/teams/${team}/alerts`, { date, days }),
  player: (id: string, date?: string) =>
    get<PlayerProfile>(`/players/${encodeURIComponent(id)}`, { date }),
  alert: (id: string) => get<Alert>(`/alerts/${encodeURIComponent(id)}`),
  addAlertAction: (id: string, body: AlertActionIn) =>
    post<Alert>(`/alerts/${encodeURIComponent(id)}/actions`, body),
  predictions: () => get<PredictionsOverview>("/predictions"),
  predictionRanking: (team: string, date: string | undefined, model: ModelType) =>
    get<PredictionRanking>(`/teams/${team}/predictions`, { date, model }),
  series: (id: string, date?: string, period: SeriesPeriod = "3m") =>
    get<PlayerSeries>(`/players/${encodeURIComponent(id)}/series`, {
      date,
      period,
    }),
  prediction: (id: string, date?: string, type: ModelType = "injury") =>
    get<PlayerPrediction>(`/players/${encodeURIComponent(id)}/prediction`, { date, type }),
  predictionHistory: (id: string, date?: string, type: ModelType = "injury", days = 120) =>
    get<PredictionHistory>(`/players/${encodeURIComponent(id)}/prediction-history`, {
      date,
      type,
      days,
    }),
  backtest: (id: string, episode: string) =>
    get<Backtest>(
      `/players/${encodeURIComponent(id)}/injuries/${encodeURIComponent(episode)}/backtest`,
    ),
  timeline: (id: string, date?: string, days = 60) =>
    get<Timeline>(`/players/${encodeURIComponent(id)}/timeline`, {
      date,
      days,
    }),
  injuries: (id: string, date?: string) =>
    get<InjuryHistory>(`/players/${encodeURIComponent(id)}/injuries`, { date }),
  modelInsights: () => get<ModelInsights>("/model-insights"),
  meta: () => get<Meta>("/meta"),
};

export type ModelType = "injury" | "recovery" | "readiness";
export type SeriesPeriod = "7d" | "28d" | "3m" | "season";

export type Result<T> = { data: T; error?: undefined } | { data?: undefined; error: string };

/** Convierte un fallo de la API en un estado de error que la página puede pintar. */
export async function safely<T>(request: Promise<T>): Promise<Result<T>> {
  try {
    return { data: await request };
  } catch (error) {
    return {
      error:
        error instanceof ApiError
          ? error.message
          : "Ha ocurrido un error inesperado al consultar los datos",
    };
  }
}
