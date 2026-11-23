"use client";
/** Cronología de la jugadora, con filtro por tipo de evento. */
import { useState } from "react";
import { Bell, Dumbbell, HeartPulse, ShieldAlert, Thermometer, Trophy } from "lucide-react";
import { EmptyState } from "@/components/ui";
import { formatWeekday } from "@/lib/format";
import type { TimelineEvent } from "@/types";

const KINDS: Record<TimelineEvent["kind"], { label: string; icon: typeof Bell }> = {
  session: { label: "Entrenamientos", icon: Dumbbell },
  match: { label: "Partidos", icon: Trophy },
  alert: { label: "Alertas", icon: Bell },
  complaint: { label: "Molestias", icon: HeartPulse },
  illness: { label: "Enfermedad", icon: Thermometer },
  episode_start: { label: "Inicio de episodio", icon: ShieldAlert },
};

export function TimelineList({ events }: { events: TimelineEvent[] }) {
  const present = (Object.keys(KINDS) as TimelineEvent["kind"][]).filter((kind) =>
    events.some((event) => event.kind === kind),
  );
  // Por defecto se ocultan los entrenamientos: son muchos y tapan lo relevante.
  const [hidden, setHidden] = useState<Set<string>>(new Set(["session"]));
  const visible = events.filter((event) => !hidden.has(event.kind));
  if (events.length === 0) return <EmptyState title="Sin eventos en este periodo" />;

  return (
    <>
      <div className="segmented" role="group" aria-label="Tipos de evento visibles">
        {present.map((kind) => (
          <button
            key={kind}
            type="button"
            aria-pressed={!hidden.has(kind)}
            onClick={() =>
              setHidden((current) => {
                const next = new Set(current);
                if (next.has(kind)) next.delete(kind);
                else next.add(kind);
                return next;
              })
            }
          >
            {KINDS[kind].label}
          </button>
        ))}
      </div>
      {visible.length === 0 ? (
        <EmptyState title="Ningún evento con los filtros elegidos" />
      ) : (
        <ol className="timeline">
          {visible.map((event, index) => {
            const Icon = KINDS[event.kind].icon;
            return (
              <li key={`${event.date}-${event.kind}-${index}`} className={`tone-${event.tone}`}>
                <span className="timeline-icon">
                  <Icon size={15} aria-hidden />
                </span>
                <time dateTime={event.date}>{formatWeekday(event.date)}</time>
                <div>
                  <strong>{event.title}</strong>
                  <p>{event.detail}</p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
