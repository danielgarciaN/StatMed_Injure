/**
 * Datos de demostración (solo si NEXT_PUBLIC_USE_MOCKS=true).
 *
 * Por defecto la app consume la API con datos SoccerMon. Este modo existe para poder
 * enseñar la interfaz sin backend. Las respuestas son capturas de la API ejecutada
 * sobre la muestra versionada (scripts/make_frontend_fixtures.py) y la app muestra un
 * banner visible "Datos de demostración". Nunca se usan para resultados ni análisis.
 */
import fixtures from "./fixtures.json" with { type: "json" };

export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

const responses = fixtures as Record<string, unknown>;

/** Devuelve la captura de la ruta pedida (los parámetros de fecha se ignoran). */
export async function mockGet<T>(path: string): Promise<T> {
  const exact = responses[path];
  if (exact !== undefined) return exact as T;
  // Cualquier jugador o equipo no capturado usa la primera captura del mismo tipo.
  const pattern = path.replace(/^\/(teams|players|alerts)\/[^/]+/, "/$1/*");
  const fallback = Object.keys(responses).find(
    (key) => key.replace(/^\/(teams|players|alerts)\/[^/]+/, "/$1/*") === pattern,
  );
  if (!fallback) throw new Error(`Sin datos de demostración para ${path}`);
  return responses[fallback] as T;
}
