import { notFound } from "next/navigation";
import { DataError, Empty, Table, value } from "@/components/data-state";
import { AlertList } from "@/features/alerts/alert-list";
import { ApiError, result } from "@/lib/api";
import { getPlayer, getPlayerHistory } from "@/services/monitoring";

export default async function PlayerProfile({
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
      <DataError message="No se pudo consultar el jugador. Comprueba la conexión con la API." />
    );
  const history = await result(getPlayerHistory(id));
  return (
    <>
      <div className="flex items-center gap-4">
        <div aria-hidden className="rounded-full bg-slate-200 p-5">
          {player.display_name}
        </div>
        <div>
          <h1>{player.display_name}</h1>
          <p>
            {value(player.position)} · {player.external_id}
          </p>
        </div>
      </div>
      <p className="my-4 text-sm">
        Hasta las últimas 100 observaciones por apartado. Sin cálculo de riesgo
        de lesión.
      </p>
      {history.error ? (
        <DataError message={history.error} />
      ) : (
        history.data && (
          <>
            <h2>Métricas por sesión</h2>
            {!history.data.metrics.length ? (
              <Empty />
            ) : (
              <Table caption="Métricas de sesiones">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Minutos</th>
                    <th>Distancia (m)</th>
                    <th>sRPE</th>
                  </tr>
                </thead>
                <tbody>
                  {history.data.metrics.map((m) => (
                    <tr key={m.id}>
                      <td>{m.date}</td>
                      <td>{value(m.minutes)}</td>
                      <td>{value(m.total_distance)}</td>
                      <td>{value(m.session_rpe)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
            <h2>Wellness</h2>
            {!history.data.wellness.length ? (
              <Empty />
            ) : (
              <Table caption="Histórico wellness">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Fatiga</th>
                    <th>Sueño</th>
                    <th>Molestias</th>
                    <th>Escala de origen</th>
                  </tr>
                </thead>
                <tbody>
                  {history.data.wellness.map((w) => (
                    <tr key={w.id}>
                      <td>{w.date}</td>
                      <td>{value(w.fatigue)}</td>
                      <td>{value(w.sleep_quality)}</td>
                      <td>{value(w.muscle_soreness)}</td>
                      <td>{value(w.scale_name)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
            <h2>Disponibilidad</h2>
            {!history.data.availability.length ? (
              <Empty />
            ) : (
              <Table caption="Histórico de disponibilidad">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Estado</th>
                    <th>Notas</th>
                  </tr>
                </thead>
                <tbody>
                  {history.data.availability.map((a) => (
                    <tr key={a.id}>
                      <td>{a.date}</td>
                      <td>{a.status}</td>
                      <td>{value(a.notes)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
            <h2>Histórico de lesiones</h2>
            {!history.data.injuries.length ? (
              <Empty>No hay lesiones registradas.</Empty>
            ) : (
              <Table caption="Lesiones registradas">
                <thead>
                  <tr>
                    <th>Inicio</th>
                    <th>Fin</th>
                    <th>Zona</th>
                    <th>Tipo</th>
                  </tr>
                </thead>
                <tbody>
                  {history.data.injuries.map((i) => (
                    <tr key={i.id}>
                      <td>{i.start_date}</td>
                      <td>{value(i.end_date)}</td>
                      <td>{value(i.body_area)}</td>
                      <td>{value(i.injury_type)}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
            <h2>Alertas</h2>
            <AlertList
              alerts={history.data.alerts}
              names={{ [id]: player.display_name }}
            />
          </>
        )
      )}
    </>
  );
}
