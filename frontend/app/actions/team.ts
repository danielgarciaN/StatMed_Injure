"use server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getTeamContext } from "@/services/monitoring";
import { TEAM_COOKIE } from "@/lib/teams";

export async function selectTeam(form: FormData) {
  const id = form.get("team");
  const context = await getTeamContext();
  if (!context.teams.some((team) => team.id === id && team.active))
    throw new Error("Plantilla no válida.");
  (await cookies()).set(TEAM_COOKIE, String(id), {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 24 * 90,
  });
  redirect("/dashboard");
}
