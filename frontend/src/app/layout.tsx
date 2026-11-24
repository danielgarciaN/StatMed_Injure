import type { Metadata } from "next";
import { Inter, Source_Serif_4 } from "next/font/google";
import { Header, Sidebar } from "@/components/shell";
import { ErrorState } from "@/components/ui";
import { safely } from "@/lib/api";
import { getSession } from "@/lib/session";
import { USE_MOCKS } from "@/mocks";
import "./globals.css";

// Interfaz: Inter (sans fina y legible, cifras tabulares). Títulos: Source Serif 4.
// Mismo contraste serif + sans que la interfaz de Claude, con fuentes libres (OFL).
const sans = Inter({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600"],
  variable: "--font-sans",
  display: "swap",
});
const serif = Source_Serif_4({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-serif",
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
      <body className={`${sans.variable} ${serif.variable}`}>
        <a className="skip-link" href="#content">
          Saltar al contenido
        </a>
        <Sidebar />
        <div className="app-main">
          {USE_MOCKS && (
            <p className="demo-banner" role="status">
              DEMO ONLY · Datos de demostración: respuestas de la API sobre una muestra real procesada
              por el pipeline. No están conectadas a la base de datos.
            </p>
          )}
          {session.data?.team.dataset_mode === "demo" && (
            <p className="validation-banner" role="status">
              MODO VALIDACIÓN · Datos SoccerMon reales junto con jugadores sintéticos de prueba
              (DEMO). Los jugadores DEMO no son observaciones reales.
            </p>
          )}
          {session.data && <Header {...session.data} />}
          <main id="content" className="page">
            {session.data ? children : <ErrorState message={session.error ?? "Sin respuesta"} />}
          </main>
          <footer className="footer">
            <span>
              StatMed Injury · Datos: SoccerMon (CC BY 4.0), 2020–2021
            </span>
            <span>Apoyo a la decisión del staff · No sustituye al criterio médico</span>
          </footer>
        </div>
      </body>
    </html>
  );
}
