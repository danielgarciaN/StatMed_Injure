import Link from "next/link";
export default function NotFound() {
  return (
    <>
      <h1>No encontrado</h1>
      <Link href="/players">Volver a jugadores</Link>
    </>
  );
}
