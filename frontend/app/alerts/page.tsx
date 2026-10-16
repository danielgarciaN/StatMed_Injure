import { DataError } from "@/components/data-state";
import { AlertList } from "@/features/alerts/alert-list";
import { result } from "@/lib/api";
import { getAlerts, getPlayers } from "@/services/monitoring";

export default async function Alerts() {
  const response = await result(Promise.all([getAlerts(), getPlayers()]));
  return (
    <>
      <h1>Alertas</h1>
      <p className="mb-4">
        Registros para revisión. Los niveles de las alertas sintéticas solo
        prueban la interfaz.
      </p>
      {response.error ? (
        <DataError message={response.error} />
      ) : (
        response.data && (
          <AlertList
            alerts={response.data[0]}
            names={Object.fromEntries(
              response.data[1].map((p) => [p.id, p.display_name]),
            )}
          />
        )
      )}
    </>
  );
}
