import { PlayerTable } from "@/features/monitoring/player-table";
import { ErrorState, Topbar } from "@/components/monitoring-ui";
import { result } from "@/lib/api";
import { getWorkspace } from "@/services/monitoring";
export default async function PlayersPage() {
  const response = await result(getWorkspace());
  if (response.error || !response.data)
    return (
      <>
        <Topbar title="Plantilla" />
        <div className="page-content">
          <ErrorState message={response.error ?? "Sin respuesta de la API."} />
        </div>
      </>
    );
  return <PlayerTable workspace={response.data} />;
}
