"use client";
import { createContext, useContext } from "react";
import type { Team } from "@/types";
import { TeamSelector } from "./team-selector";
const TeamContext = createContext<{ teams: Team[]; selected: string }>({
  teams: [],
  selected: "",
});
export function TeamProvider({
  children,
  teams,
  selected,
}: {
  children: React.ReactNode;
  teams: Team[];
  selected: string;
}) {
  return (
    <TeamContext.Provider value={{ teams, selected }}>
      {children}
    </TeamContext.Provider>
  );
}
export function useSelectedTeam() {
  const { teams, selected } = useContext(TeamContext);
  return teams.find((team) => team.id === selected);
}
export function HeaderTeamSelector() {
  return <TeamSelector {...useContext(TeamContext)} />;
}
