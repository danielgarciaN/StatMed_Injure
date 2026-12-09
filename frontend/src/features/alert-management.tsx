"use client";
/**
 * Gestión de la alerta: cerrar el ciclo alerta → revisión → actuación → resolución.
 * Todo lo que se escribe aquí es MANUAL (staff) y se muestra separado del contenido
 * generado automáticamente por el sistema.
 */
import { useActionState } from "react";
import { recordAlertAction, type ActionState } from "@/app/alerts/[id]/actions";
import type { Alert } from "@/types";

const STATUS_OPTIONS = [
  { value: "in_follow_up", label: "En seguimiento" },
  { value: "resolved", label: "Resuelta" },
  { value: "dismissed", label: "Descartada" },
  { value: "pending", label: "Pendiente" },
];

function dateTime(value: string) {
  return new Intl.DateTimeFormat("es-ES", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    // Misma zona en servidor (UTC en Vercel) y navegador: evita errores de hidratación.
    timeZone: "Europe/Madrid",
  }).format(new Date(value));
}

export function AlertManagement({ alert }: { alert: Alert }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(
    recordAlertAction.bind(null, alert.alert_id),
    {},
  );
  return (
    <section
      className="section alert-management"
      aria-labelledby="management-title"
    >
      <div className="section-head">
        <div>
          <h2 id="management-title">Gestión de la alerta</h2>
          <p>Registro manual del staff. No lo genera el sistema.</p>
        </div>
        <span className={`status-chip status-${alert.status}`}>
          {alert.status_label}
        </span>
      </div>

      <ol className="alert-history">
        <li className="history-system">
          <span className="source-tag source-seguimiento">Sistema</span>
          <strong>Alerta generada</strong> · {alert.n_signals}{" "}
          {alert.n_signals === 1 ? "cambio detectado" : "cambios detectados"}
        </li>
        {alert.actions.map((item) => (
          <li key={item.action_id} className="history-staff">
            <span className="source-tag source-staff">Staff</span>
            <strong>{item.status_label}</strong>
            {item.action && <> · {item.action}</>}
            <span className="muted">
              {" "}
              · {item.author} · {dateTime(item.created_at)}
            </span>
            {item.note && <p className="history-note">{item.note}</p>}
          </li>
        ))}
      </ol>

      <form action={submit} className="action-form">
        <label>
          Estado
          <select name="status" defaultValue="in_follow_up" required>
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Actuación
          <input
            name="action"
            maxLength={200}
            placeholder="p. ej. conversación con el jugador"
          />
        </label>
        <label className="wide">
          Observación
          <textarea name="note" maxLength={2000} rows={3} />
        </label>
        <label>
          Autor
          <input
            name="author"
            maxLength={80}
            required
            placeholder="Nombre o iniciales"
          />
        </label>
        <div className="action-form-foot">
          <button type="submit" className="button" disabled={pending}>
            {pending ? "Guardando…" : "Registrar actuación"}
          </button>
          {state.error && <span className="form-error">{state.error}</span>}
          {state.ok && <span className="form-ok">Actuación registrada.</span>}
        </div>
      </form>
    </section>
  );
}
