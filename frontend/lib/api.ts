import "server-only";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const base =
    process.env.API_BASE_URL ||
    (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");
  if (!base) throw new ApiError(503, "API no configurada");
  const token = process.env.API_ACCESS_TOKEN;
  let response: Response;
  try {
    response = await fetch(`${base.replace(/\/$/, "")}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
  } catch {
    throw new ApiError(503, "API no disponible");
  }
  if (!response.ok)
    throw new ApiError(response.status, "No se pudieron consultar los datos");
  return response.json() as Promise<T>;
}

export type ApiResult<T> =
  { data: T; error?: never } | { data?: never; error: string };
export async function result<T>(request: Promise<T>): Promise<ApiResult<T>> {
  try {
    return { data: await request };
  } catch {
    return {
      error:
        "No se pudo conectar con la API. Comprueba que el backend esté disponible y la conexión configurada.",
    };
  }
}
