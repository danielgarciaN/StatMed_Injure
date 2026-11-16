/** Plantilla — "¿Qué jugadora necesita revisión?" */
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
        question={`¿Qué jugadora de ${data.team.name} necesita revisión el ${formatDay(data.date)}?`}
      />
      <p className="page-note">
        Cada valor se compara con lo habitual de esa jugadora (sus 4 semanas anteriores), no con
        el resto del equipo. En bienestar, un valor más alto es mejor.
      </p>
      <SquadTable players={data.players} />
    </>
  );
}
