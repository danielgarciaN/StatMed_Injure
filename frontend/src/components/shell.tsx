"use client";
/** Estructura fija de la app: barra lateral (5 secciones) y cabecera con selector global. */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import {
  Activity,
  Bell,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  LayoutDashboard,
  Users,
} from "lucide-react";
import { selectDate, selectTeam } from "@/app/actions";
import { formatDay } from "@/lib/format";
import type { Team } from "@/types";

const NAVIGATION = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/players", label: "Plantilla", icon: Users },
  { href: "/alerts", label: "Alertas", icon: Bell },
  { href: "/analysis", label: "Análisis", icon: ChartNoAxesCombined },
  { href: "/predictions", label: "Predicciones", icon: BrainCircuit },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="sidebar">
      <Link href="/dashboard" className="brand" aria-label="StatMed Injury · inicio">
        <span className="brand-mark">
          <Activity size={22} aria-hidden />
        </span>
        <span>
          StatMed<small>INJURY</small>
        </span>
      </Link>
      <nav aria-label="Navegación principal">
        {NAVIGATION.map(({ href, label, icon: Icon }) => {
          const active = pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`nav-link${active ? " active" : ""}`}
              aria-current={active ? "page" : undefined}
            >
              <Icon size={18} aria-hidden />
              {label}
            </Link>
          );
        })}
      </nav>
      <p className="sidebar-note">
        Apoyo a la decisión del staff. No diagnostica ni predice lesiones.
      </p>
    </aside>
  );
}

export function Header({
  teams,
  team,
  date,
  isDefaultDate,
}: {
  teams: Team[];
  team: Team;
  date: string;
  isDefaultDate: boolean;
}) {
  const dateForm = useRef<HTMLFormElement>(null);
  return (
    <header className="header">
      <form action={selectTeam} className="header-field">
        <label htmlFor="team">Equipo</label>
        <select
          id="team"
          name="team"
          defaultValue={team.team_id}
          key={team.team_id}
          onChange={(event) => event.currentTarget.form?.requestSubmit()}
        >
          {teams.map((item) => (
            <option key={item.team_id} value={item.team_id}>
              {item.name}
            </option>
          ))}
        </select>
      </form>
      <form action={selectDate} className="header-field" ref={dateForm}>
        <label htmlFor="date">
          <CalendarDays size={14} aria-hidden /> Fecha de consulta
        </label>
        <input
          id="date"
          name="date"
          type="date"
          defaultValue={date}
          key={`${team.team_id}-${date}`}
          min={team.first_date}
          max={team.last_date}
          onChange={(event) => {
            if (event.currentTarget.value) dateForm.current?.requestSubmit();
          }}
        />
      </form>
      {!isDefaultDate && (
        <form action={selectDate}>
          <input type="hidden" name="date" value="" />
          <button className="link-button" type="submit">
            Volver al último día con datos ({formatDay(team.default_date)})
          </button>
        </form>
      )}
      <p className="header-source">
        Datos históricos SoccerMon · {formatDay(team.first_date)} –{" "}
        {formatDay(team.last_date)}
      </p>
    </header>
  );
}
