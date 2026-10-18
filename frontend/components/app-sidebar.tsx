"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  LayoutDashboard,
  Users,
  Bell,
  ChartNoAxesCombined,
  ArrowUpRight,
  UserRound,
} from "lucide-react";

const navigation = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/players", label: "Plantilla", icon: Users },
  { href: "/alerts", label: "Alertas", icon: Bell },
  { href: "/analysis", label: "Análisis", icon: ChartNoAxesCombined },
];
export function AppSidebar() {
  const pathname = usePathname();
  return (
    <aside className="sidebar">
      <Link
        href="/dashboard"
        className="brand"
        aria-label="StatMed · Dashboard"
      >
        <span className="brand-mark">
          <Activity size={25} />
        </span>
        <span>
          StatMed<small>PERFORMANCE</small>
        </span>
      </Link>
      <div className="workspace-label">
        <span className="workspace-initial">SM</span>
        <div>
          Área de rendimiento<small>Monitorización de plantilla</small>
        </div>
      </div>
      <p className="nav-caption">ESPACIO DE TRABAJO</p>
      <nav aria-label="Navegación principal">
        {navigation.map(({ href, label, icon: Icon }) => {
          const active =
            pathname.startsWith(href) ||
            (href === "/players" && pathname === "/team");
          return (
            <Link
              key={href}
              href={href}
              prefetch={false}
              className={`nav-link ${active ? "active" : ""}`}
              aria-current={active ? "page" : undefined}
            >
              <Icon size={19} aria-hidden />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="sidebar-context">
        <Activity size={18} />
        <strong>El contexto importa.</strong>
        <p>Cada jugador, su propio punto de referencia.</p>
        <Link href="/analysis" prefetch={false}>
          Explorar histórico <ArrowUpRight size={15} />
        </Link>
      </div>
      <div className="sidebar-user">
        <span className="user-avatar">
          <UserRound size={18} />
        </span>
        <div>
          Workspace del club<small>Staff · sin sesión personal</small>
        </div>
      </div>
    </aside>
  );
}
