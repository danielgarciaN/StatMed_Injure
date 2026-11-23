/** Contexto global de la sesión: equipo y fecha de consulta (en cookies, persisten al navegar). */
import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { api } from "@/lib/api";
import type { Team } from "@/types";

export const TEAM_COOKIE = "statmed-team";
export const DATE_COOKIE = "statmed-date";

export type Session = {
  teams: Team[];
  team: Team;
  /** Fecha elegida por el usuario; si no hay, la API usa el último día con datos. */
  date: string;
  isDefaultDate: boolean;
};

export const getSession = cache(async (): Promise<Session> => {
  const [teams, store] = await Promise.all([api.teams(), cookies()]);
  const team =
    teams.find((item) => item.team_id === store.get(TEAM_COOKIE)?.value) ??
    teams[0];
  const chosen = store.get(DATE_COOKIE)?.value;
  const valid =
    chosen !== undefined &&
    /^\d{4}-\d{2}-\d{2}$/.test(chosen) &&
    chosen >= team.first_date &&
    chosen <= team.last_date;
  return {
    teams,
    team,
    date: valid ? chosen : team.default_date,
    isDefaultDate: !valid || chosen === team.default_date,
  };
});
