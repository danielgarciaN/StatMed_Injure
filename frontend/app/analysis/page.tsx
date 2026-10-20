import { demoExtras } from "@/mocks/adapter";
import { notFound } from "next/navigation";
import { Analysis } from "@/features/monitoring/analysis";
import { EmptyState, ErrorState, Topbar } from "@/components/monitoring-ui";
import { result } from "@/lib/api";
import {
  getOverview,
  getPlayers,
  getPlayerHistory,
} from "@/services/monitoring";

export default async function AnalysisPage({
  searchParams,
}: {
  searchParams: Promise<{ player?: string | string[] }>;
}) {
  const query = await searchParams;
  const response = await result(Promise.all([getPlayers(), getOverview()]));
  if (response.error || !response.data)
    return (
      <div className="page-content">
        <ErrorState message={response.error ?? "Sin respuesta de la API."} />
      </div>
    );
  const [players, overview] = response.data;
  if (!players.length)
    return (
      <>
        <Topbar title="Análisis" />
        <div className="page-content">
          <h1>Análisis individual</h1>
          <EmptyState title="Añade jugadores para consultar su evolución." />
        </div>
      </>
    );
  const selectedId =
    typeof query.player === "string" ? query.player : players[0].id;
  const player = players.find((p) => p.id === selectedId);
  if (!player) notFound();
  const history = await result(getPlayerHistory(player.id));
  if (history.error || !history.data)
    return (
      <div className="page-content">
        <ErrorState message={history.error ?? "Sin histórico."} />
      </div>
    );
  return (
    <Analysis
      key={player.id}
      players={players}
      player={player}
      history={history.data}
      overview={overview}
      extras={demoExtras(player, overview.sources)}
    />
  );
}
