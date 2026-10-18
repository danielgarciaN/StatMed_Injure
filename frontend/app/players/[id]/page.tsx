import { notFound } from "next/navigation";
import { PlayerProfile } from "@/features/monitoring/player-profile";
import { ErrorState, Topbar } from "@/components/monitoring-ui";
import { ApiError, result } from "@/lib/api";
import {
  getOverview,
  getPlayer,
  getPlayerHistory,
} from "@/services/monitoring";
export default async function PlayerPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)
  )
    notFound();
  const player = await getPlayer(id).catch((error) => {
    if (error instanceof ApiError && error.status === 404) notFound();
    return null;
  });
  if (!player)
    return (
      <div className="page-content">
        <ErrorState message="No se pudo consultar el jugador. Comprueba la conexión con la API." />
      </div>
    );
  const response = await result(
    Promise.all([getPlayerHistory(id), getOverview()]),
  );
  if (response.error || !response.data)
    return (
      <>
        <Topbar title={player.display_name} />
        <div className="page-content">
          <ErrorState message={response.error ?? "Sin respuesta de la API."} />
        </div>
      </>
    );
  return (
    <PlayerProfile
      player={player}
      history={response.data[0]}
      overview={response.data[1]}
    />
  );
}
