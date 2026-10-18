import { Dashboard } from "@/features/monitoring/dashboard";
import { ErrorState, Topbar } from "@/components/monitoring-ui";
import { result } from "@/lib/api";
import { getWorkspace } from "@/services/monitoring";
export default async function DashboardPage() {
  const response = await result(getWorkspace());
  if (response.error || !response.data)
    return (
      <>
        <Topbar title="Dashboard" />
        <div className="page-content">
          <ErrorState message={response.error ?? "Sin respuesta de la API."} />
        </div>
      </>
    );
  return <Dashboard workspace={response.data} />;
}
