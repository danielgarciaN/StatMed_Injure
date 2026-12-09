/**
 * Resumen del seguimiento: las cuatro preguntas del fisioterapeuta en < 30 segundos.
 * Todo el texto lo genera la API desde datos (determinista, sin LLM). Cada frase muestra
 * su procedencia: SEGUIMIENTO (estadística individual), PREDICCIÓN (modelo aprobado) o
 * CONTEXTO (calidad / cobertura del dato). Nunca se presentan como la misma lógica.
 */
import type { FollowUpSummary } from "@/types";

const SOURCE_LABELS = {
  seguimiento: "Seguimiento",
  prediccion: "Predicción",
  contexto: "Contexto del dato",
} as const;

export function FollowUpSummaryBlock({ summary }: { summary: FollowUpSummary }) {
  return (
    <section className="summary-block" aria-labelledby="summary-title">
      <h2 id="summary-title">Resumen del seguimiento</h2>
      <div className="summary-grid">
        <div className="summary-q">
          <h3>¿Qué le está pasando?</h3>
          <ul>
            {summary.what.map((item) => (
              <li key={item.text} className={`summary-item tone-text-${item.tone}`}>
                <span className={`source-tag source-${item.source}`}>{SOURCE_LABELS[item.source]}</span>
                {item.text}
              </li>
            ))}
          </ul>
        </div>
        <div className="summary-q">
          <h3>¿Por qué revisarlo?</h3>
          <p>{summary.why ?? "Sin alertas activas."}</p>
        </div>
        <div className="summary-q">
          <h3>¿Qué podría pasar mañana?</h3>
          {summary.tomorrow_items.length > 0 ? (
            <ul>
              {summary.tomorrow_items.map((item) => (
                <li key={item.text} className={`summary-item tone-text-${item.tone}`}>
                  <span className="source-tag source-prediccion">Predicción</span>
                  {item.text}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Sin estimación para mañana (sin cuestionario hoy o sin modelo aprobado).</p>
          )}
        </div>
        <div className="summary-q">
          <h3>¿Qué conviene comprobar?</h3>
          {summary.checks.length ? (
            <ul className="check-list">
              {summary.checks.map((check) => (
                <li key={check}>{check}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">Nada específico con los datos disponibles.</p>
          )}
        </div>
      </div>
      <p className="summary-foot">
        Generado automáticamente con los datos del jugador. No es una indicación clínica: el
        profesional decide.
      </p>
    </section>
  );
}
