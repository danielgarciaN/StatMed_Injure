import { AlertsView } from "@/features/monitoring/alerts";
import { ErrorState, Topbar } from "@/components/monitoring-ui";
import { result } from "@/lib/api";
import { getAlerts, getOverview, getPlayers } from "@/services/monitoring";
export default async function AlertsPage() {
  const response = await result(
    Promise.all([getAlerts(), getPlayers(), getOverview()]),
  );
  if (response.error || !response.data)
    return (
      <>
        <Topbar title="Alertas" />
        <div className="page-content">
          <ErrorState message={response.error ?? "Sin respuesta de la API."} />
        </div>
      </>
    );
  const [alerts, players, overview] = response.data;
  return <AlertsView alerts={alerts} players={players} overview={overview} />;
}
