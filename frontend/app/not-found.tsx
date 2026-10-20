import Link from "next/link";
import { Topbar } from "@/components/monitoring-ui";
export default function NotFound() {
  return (
    <>
      <Topbar title="No encontrado" />
      <div className="page-content">
        <p className="eyebrow">STATMED · 404</p>
        <h1>No encontrado</h1>
        <p className="muted">
          No existe un jugador o una página con este identificador.
        </p>
        <Link className="button secondary" href="/players">
          Volver a plantilla
        </Link>
      </div>
    </>
  );
}
