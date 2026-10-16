"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div role="alert">
      <h1>No se pudo cargar la página</h1>
      <button onClick={reset}>Reintentar</button>
    </div>
  );
}
