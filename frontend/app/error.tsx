"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div className="page-content" role="alert">
      <h1>No se pudo cargar la página</h1>
      <p className="muted">Vuelve a intentarlo para consultar los datos.</p>
      <button className="button" onClick={reset}>
        Reintentar
      </button>
    </div>
  );
}
