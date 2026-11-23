/** Plantilla — "¿Qué jugador necesita revisión?" */
import { ErrorState, PageTitle } from "@/components/ui";
import { SquadTable } from "@/features/squad-table";
import { api, safely } from "@/lib/api";
import { formatDay } from "@/lib/format";
import { getSession } from "@/lib/session";

export const metadata = { title: "Plantilla" };

export default async function PlayersPage() {
  const session = await getSession();
  const { data, error } = await safely(api.squad(session.team.team_id, session.date));
  if (!data) return <ErrorState message={error} />;
  return (
    <>
      <PageTitle
        title="Plantilla"
        question={`${data.team.name} · ${formatDay(data.date)} · ${data.players.length} jugadores`}
      />
      <SquadTable players={data.players} />
    </>
  );
}
