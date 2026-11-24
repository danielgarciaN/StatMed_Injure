"use client";
/**
 * Cronología del jugador, con filtro por tipo de evento. Distingue entrenamiento, partido,
 * descanso, SIN DATO (no es descanso ni carga 0), molestias, alertas, predicciones y
 * actuaciones manuales del staff. Los tramos sin dato o de descanso vienen agrupados.
 */
import { useState } from "react";
import {
  Bell,
  BrainCircuit,
  CircleHelp,
  ClipboardPen,
  Dumbbell,
  HeartPulse,
  Moon,
  ShieldAlert,
  Thermometer,
  Trophy,
} from "lucide-react";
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
  rest: { label: "Descanso", icon: Moon },
  no_data: { label: "Sin dato", icon: CircleHelp },
  prediction: { label: "Predicción", icon: BrainCircuit },
  staff_action: { label: "Actuación del staff", icon: ClipboardPen },
};
const SOURCE_LABELS: Record<TimelineEvent["source"], string | null> = {
  dato: null,
  seguimiento: "Seguimiento",
  modelo: "Modelo",
  staff: "Staff · manual",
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
                  <strong>
                    {event.title}
                    {SOURCE_LABELS[event.source] && (
                      <span className={`source-tag source-${event.source}`}>{SOURCE_LABELS[event.source]}</span>
                    )}
                  </strong>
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
