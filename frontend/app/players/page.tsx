import Link from "next/link";
import { DataError, Empty, value } from "@/components/data-state";
import { result } from "@/lib/api";
import { getPlayers } from "@/services/monitoring";

export default async function Players() {
  const response = await result(getPlayers());
  return (
    <>
      <h1>Jugadores</h1>
      {response.error ? (
        <DataError message={response.error} />
      ) : response.data?.length ? (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {response.data.map((p) => (
            <li
              key={p.id}
              className="rounded border border-slate-200 bg-white p-4"
            >
              <Link href={`/players/${p.id}`}>{p.display_name}</Link>
              <p>
                {value(p.position)} · {p.active ? "Activo" : "Inactivo"}
              </p>
            </li>
          ))}
        </ul>
      ) : (
        <Empty />
      )}
    </>
  );
}
