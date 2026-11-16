"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div className="error-state" role="alert">
      <strong>No se pudo cargar la página</strong>
      <p>Ha ocurrido un error inesperado. Vuelve a intentarlo.</p>
      <button className="button" onClick={reset}>
        Reintentar
      </button>
    </div>
  );
}
