import type { Metadata } from "next";
import localFont from "next/font/local";
import { Header, Sidebar } from "@/components/shell";
import { ErrorState } from "@/components/ui";
import { safely } from "@/lib/api";
import { getSession } from "@/lib/session";
import { USE_MOCKS } from "@/mocks";
import "./globals.css";

const barlow = localFont({
  src: [
    { path: "./fonts/Barlow-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/Barlow-SemiBold.ttf", weight: "600", style: "normal" },
  ],
  variable: "--font-barlow",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "StatMed Injury", template: "%s · StatMed Injury" },
  description:
    "Monitorización preventiva y apoyo a la decisión para el staff de un equipo de fútbol",
};
export const dynamic = "force-dynamic";

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const session = await safely(getSession());
  return (
    <html lang="es">
      <body className={barlow.variable}>
        <a className="skip-link" href="#content">
          Saltar al contenido
        </a>
        <Sidebar />
        <div className="app-main">
          {USE_MOCKS && (
            <p className="demo-banner" role="status">
              Datos de demostración · capturas de una muestra, no conectadas a la base de datos
            </p>
          )}
          {session.data && <Header {...session.data} />}
          <main id="content" className="page">
            {session.data ? children : <ErrorState message={session.error ?? "Sin respuesta"} />}
          </main>
          <footer className="footer">
            <span>
              StatMed Injury · Datos: SoccerMon (CC BY 4.0), dos equipos femeninos, 2020–2021
            </span>
            <span>Apoyo a la decisión del staff · No sustituye al criterio médico</span>
          </footer>
        </div>
      </body>
    </html>
  );
}
