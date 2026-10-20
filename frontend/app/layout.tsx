import type { Metadata } from "next";
import { AppSidebar } from "@/components/app-sidebar";
import "./globals.css";
import { getTeamContext } from "@/services/monitoring";
import { TeamProvider } from "@/components/team-context";
import localFont from "next/font/local";
const barlow = localFont({
  src: [
    { path: "./fonts/Barlow-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/Barlow-SemiBold.ttf", weight: "600", style: "normal" },
  ],
  variable: "--font-barlow",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "StatMed · Performance", template: "%s · StatMed" },
  description: "Monitorización longitudinal de rendimiento para el staff",
};
export const dynamic = "force-dynamic";
export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const context = await getTeamContext().catch(() => null);
  return (
    <html lang="es">
      <body className={barlow.variable}>
        <TeamProvider
          teams={context?.teams ?? []}
          selected={context?.selected.id ?? ""}
        >
          <a className="skip-link" href="#content">
            Saltar al contenido
          </a>
          <AppSidebar />
          <main id="content" className="app-main">
            {children}
            <footer className="app-footer">
              <span>StatMed · Área de rendimiento</span>
              <span>
                Apoyo a la revisión del staff · Sin predicción de lesiones
              </span>
            </footer>
          </main>
        </TeamProvider>
      </body>
    </html>
  );
}
