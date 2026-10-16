import Link from "next/link";
import { DataError } from "@/components/data-state";
import { result } from "@/lib/api";
import { getOverview } from "@/services/monitoring";

export default async function Home() {
  const response = await result(getOverview());
  return (
    <>
      <h1>Monitorización preventiva</h1>
      <p>Información longitudinal para apoyar la revisión del staff.</p>
      {response.error ? (
        <DataError message={response.error} />
      ) : (
        response.data && (
          <>
            <p className="my-4">
              {response.data.players.length} jugadores ·{" "}
              {response.data.players.reduce((n, p) => n + p.active_alerts, 0)}{" "}
              alertas pendientes.
            </p>
            {response.data.sources.map((source) => (
              <p key={source.id} className="my-3 rounded border bg-white p-4">
                Fuente: <strong>{source.name}</strong> ({source.kind}).{" "}
                {source.description}
              </p>
            ))}
          </>
        )
      )}
      <p className="mt-6">
        <Link href="/team">Abrir vista de plantilla</Link>
      </p>
    </>
  );
}
