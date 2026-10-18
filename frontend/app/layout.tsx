import type { Metadata } from "next";
import { AppSidebar } from "@/components/app-sidebar";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "StatMed · Performance", template: "%s · StatMed" },
  description: "Monitorización longitudinal de rendimiento para el staff",
};
export const dynamic = "force-dynamic";
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>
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
      </body>
    </html>
  );
}
