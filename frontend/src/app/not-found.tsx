import Link from "next/link";

export default function NotFound() {
  return (
    <div className="empty-state">
      <div>
        <strong>Página no encontrada</strong>
        <p>
          <Link className="text-link" href="/dashboard">
            Volver al dashboard
          </Link>
        </p>
      </div>
    </div>
  );
}
