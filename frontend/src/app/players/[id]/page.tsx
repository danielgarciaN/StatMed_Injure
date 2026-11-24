import { redirect } from "next/navigation";

/** La ficha del jugador vive en Análisis: se mantiene esta ruta como atajo. */
export default async function PlayerPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  redirect(`/analysis?player=${encodeURIComponent(decodeURIComponent(id))}`);
}
