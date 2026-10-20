"use client";
import { useFormStatus } from "react-dom";
import { selectTeam } from "@/app/actions/team";
import type { Team } from "@/types";
import { UsersRound } from "lucide-react";

function TeamOptions({ teams, selected }: { teams: Team[]; selected: string }) {
  const { pending } = useFormStatus();
  return (
    <>
      <label htmlFor="global-team">
        <UsersRound size={14} aria-hidden />
        Plantilla actual
      </label>
      <select
        id="global-team"
        name="team"
        defaultValue={selected}
        key={selected}
        disabled={pending}
        onChange={(event) => event.currentTarget.form?.requestSubmit()}
      >
        {teams.map((team) => (
          <option value={team.id} key={team.id}>
            {team.name}
            {team.demo ? " · Demo" : ""}
          </option>
        ))}
      </select>
      <small aria-live="polite">
        {pending
          ? "Cambiando plantilla…"
          : teams.find((team) => team.id === selected)?.demo
            ? "Plantilla de demostración"
            : "Asignación pendiente en backend"}
      </small>
    </>
  );
}
export function TeamSelector(props: { teams: Team[]; selected: string }) {
  if (!props.teams.length)
    return <p className="small">Plantillas no disponibles</p>;
  return (
    <form action={selectTeam} className="team-selector">
      <TeamOptions {...props} />
    </form>
  );
}
