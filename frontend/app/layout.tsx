import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "StatMed · Desarrollo",
  description: "Monitorización longitudinal para el staff",
};
export const dynamic = "force-dynamic";

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>
        <a className="sr-only focus:not-sr-only" href="#content">
          Saltar al contenido
        </a>
        <header className="border-b border-slate-200 bg-white p-4">
          <nav
            aria-label="Navegación principal"
            className="mx-auto flex max-w-6xl flex-wrap gap-6"
          >
            <strong>StatMed</strong>
            <Link href="/">Inicio</Link>
            <Link href="/team">Plantilla</Link>
            <Link href="/players">Jugadores</Link>
            <Link href="/alerts">Alertas</Link>
          </nav>
        </header>
        <div className="bg-amber-50 p-3 text-center text-sm">
          Prototipo de desarrollo. No predice lesiones ni establece criterios
          clínicos.
        </div>
        <main id="content">{children}</main>
      </body>
    </html>
  );
}
