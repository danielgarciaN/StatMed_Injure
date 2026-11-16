"use server";
/** Acciones del selector global (equipo y fecha). Se guardan en cookies para persistir al navegar. */
import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";
import { DATE_COOKIE, TEAM_COOKIE } from "@/lib/session";

const COOKIE_OPTIONS = {
  httpOnly: true,
  sameSite: "lax" as const,
  secure: process.env.NODE_ENV === "production",
  path: "/",
  maxAge: 60 * 60 * 24 * 90,
};

export async function selectTeam(form: FormData) {
  const teamId = String(form.get("team") ?? "");
  const teams = await api.teams();
  if (!teams.some((team) => team.team_id === teamId))
    throw new Error("Equipo no válido");
  const store = await cookies();
  store.set(TEAM_COOKIE, teamId, COOKIE_OPTIONS);
  // Cada equipo tiene su propio periodo: al cambiar se vuelve a su último día con datos.
  store.delete(DATE_COOKIE);
  revalidatePath("/", "layout");
}

export async function selectDate(form: FormData) {
  const date = String(form.get("date") ?? "");
  const store = await cookies();
  if (/^\d{4}-\d{2}-\d{2}$/.test(date))
    store.set(DATE_COOKIE, date, COOKIE_OPTIONS);
  else store.delete(DATE_COOKIE);
  revalidatePath("/", "layout");
}
