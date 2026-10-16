import Link from "next/link";
import { Empty, Table } from "@/components/data-state";
import type { Alert } from "@/types";

export function AlertList({
  alerts,
  names = {},
}: {
  alerts: Alert[];
  names?: Record<string, string>;
}) {
  if (!alerts.length) return <Empty>No hay alertas registradas.</Empty>;
  return (
    <Table caption="Alertas registradas">
      <thead>
        <tr>
          <th>Jugador</th>
          <th>Fecha UTC</th>
          <th>Nivel almacenado</th>
          <th>Estado</th>
          <th>Motivo</th>
        </tr>
      </thead>
      <tbody>
        {alerts.map((alert) => (
          <tr key={alert.id}>
            <td>
              <Link href={`/players/${alert.player_id}`}>
                {names[alert.player_id] ?? "Ver jugador"}
              </Link>
            </td>
            <td>{alert.occurred_at.slice(0, 10)}</td>
            <td>{alert.severity}</td>
            <td>{alert.status}</td>
            <td>{alert.reason}</td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
}
