"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  LayoutDashboard,
  Users,
  Bell,
  ChartNoAxesCombined,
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
    </aside>
  );
}
