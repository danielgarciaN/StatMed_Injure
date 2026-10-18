// Called by the server API client at request time: bindings do not exist at build time.
export function backendUrl(
  path: string,
  env: Record<string, string | undefined> = process.env,
): URL | undefined {
  const base =
    env.BACKEND_INTERNAL_URL ||
    env.API_BASE_URL ||
    (env.NODE_ENV === "development" && !env.VERCEL
      ? "http://127.0.0.1:8000"
      : undefined);
  if (!base) return undefined;
  // Preserve any path prefix supplied by the binding and the API's /api/v1 prefix.
  return new URL(path.replace(/^\/+/, ""), `${base.replace(/\/+$/, "")}/`);
}
