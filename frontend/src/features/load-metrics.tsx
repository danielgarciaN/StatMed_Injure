/**
 * Métricas de carga con nombre explícito. Cada una tiene su definición (icono de info):
 * "carga semanal habitual" (referencia individual) no es lo mismo que el "promedio semanal
 * de los últimos 28 días" ni que el ratio 7:28. Valores y textos llegan de la API.
 */
import { InfoTip } from "@/components/player";
import type { LoadSummary } from "@/types";

export function LoadMetrics({ load }: { load: LoadSummary }) {
  return (
    <div className="load-metrics">
      {load.metrics.map((metric) => (
        <div
          key={metric.key}
          className={`stat-tile ${metric.key === "load_7d" && load.load_7d.tone === "unfavorable" ? "stat-attention" : "stat-neutral"}`}
        >
          <span className="stat-label">
            {metric.label}
            <InfoTip text={metric.help} />
          </span>
          <strong className="stat-value">{metric.value_text}</strong>
          {metric.detail && <span className="stat-note">{metric.detail}</span>}
        </div>
      ))}
    </div>
  );
}
