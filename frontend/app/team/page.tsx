import Link from "next/link";
import { DataError, Empty, Table, value } from "@/components/data-state";
import { result } from "@/lib/api";
import { getOverview } from "@/services/monitoring";

export default async function Team() {
  const response = await result(getOverview());
  return (
    <>
      <h1>Plantilla</h1>
      <p className="mb-4">
        Últimas observaciones disponibles. «—» significa dato ausente; la
        prioridad aún no está definida.
      </p>
      {response.error ? (
        <DataError message={response.error} />
      ) : (
        response.data && (
          <>
            <p className="mb-4 text-sm">
              Fecha de consulta: {response.data.as_of}. Fuentes:{" "}
              {response.data.sources
                .map((s) => `${s.name} (${s.kind})`)
                .join(", ")}
              .
            </p>
            {!response.data.players.length ? (
              <Empty />
            ) : (
              <Table caption="Estado de la plantilla">
                <thead>
                  <tr>
                    <th>Jugador</th>
                    <th>Disponibilidad / fecha</th>
                    <th>Carga sRPE / fecha</th>
                    <th>Fatiga / molestias</th>
                    <th>Alertas</th>
                    <th>Prioridad</th>
                  </tr>
                </thead>
                <tbody>
                  {response.data.players.map((p) => (
                    <tr key={p.player_id}>
                      <td>
                        <Link href={`/players/${p.player_id}`}>
                          {p.display_name}
                        </Link>
                        <br />
                        {value(p.position)}
                      </td>
                      <td>
                        {value(p.availability)}
                        <br />
                        <small>{value(p.availability_date)}</small>
                      </td>
                      <td>
                        {value(p.workload)}
                        <br />
                        <small>{value(p.workload_date)}</small>
                      </td>
                      <td>
                        {value(p.fatigue)} / {value(p.soreness)}
                        <br />
                        <small>{value(p.wellness_date)}</small>
                      </td>
                      <td>
                        {p.active_alerts} · {value(p.highest_alert_level)}
                      </td>
                      <td>{value(p.review_priority)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </>
        )
      )}
    </>
  );
}
