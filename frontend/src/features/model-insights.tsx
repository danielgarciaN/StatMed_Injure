/**
 * Área de MODELO (separada del seguimiento diario).
 *
 * PredictionPanel: salida del modelo para un jugador. Si no hay modelo aprobado, dice
 * "No disponible todavía" y por qué. Nunca muestra niveles ni factores inventados: los
 * factores vienen de la explicación real del modelo (p. ej. SHAP).
 */
import Link from "next/link";
import { EmptyState } from "@/components/ui";
import { formatDay } from "@/lib/format";
import type { PlayerPrediction } from "@/types";

const LEVEL_TONE: Record<string, string> = {
  low: "normal",
  moderate: "attention",
  elevated: "priority",
  insufficient_data: "no_data",
};
const STATUS_TONE: Record<string, string> = {
  approved: "normal",
  experimental: "attention",
  rejected: "no_data",
  none: "no_data",
};

function horizonText(prediction: PlayerPrediction) {
  if (prediction.horizon_days === 1) return "Mañana";
  return prediction.horizon_days ? `Próximos ${prediction.horizon_days} días` : "";
}

/** Estado del modelo (aprobado / experimental / no disponible): siempre visible. */
export function ModelStatusBadge({ prediction }: { prediction: PlayerPrediction }) {
  return (
    <span className={`badge badge-${STATUS_TONE[prediction.status] ?? "no_data"}`}>
      <span className="dot" aria-hidden />
      {prediction.status === "approved" ? "Modelo aprobado" : prediction.status_label}
    </span>
  );
}

/** Resumen de una línea para las tarjetas de la cabecera del perfil. */
export function PredictionSummary({ prediction }: { prediction: PlayerPrediction }) {
  if (!prediction.available && prediction.status === "approved")
    return (
      <div className="dual-value">
        <span className="badge badge-no_data">
          <span className="dot" aria-hidden />
          Sin predicción hoy
        </span>
        <span className="muted">Modelo aprobado</span>
      </div>
    );
  if (!prediction.available)
    return (
      <div className="dual-value">
        <ModelStatusBadge prediction={prediction} />
      </div>
    );
  return (
    <div className="dual-value">
      <span className={`badge badge-${LEVEL_TONE[prediction.level ?? ""] ?? "no_data"}`}>
        <span className="dot" aria-hidden />
        {prediction.level_label}
      </span>
      <span className="muted">{horizonText(prediction)}</span>
    </div>
  );
}

/**
 * Resultado del modelo para ESTE jugador. Solo lo relevante: qué estima, el nivel, el
 * percentil explicado (no es una probabilidad) y los factores con su valor real. El
 * funcionamiento del modelo se explica en la página Predicciones.
 */
export function PredictionPanel({ prediction }: { prediction: PlayerPrediction }) {
  return (
    <div className="prediction">
      {!prediction.available ? (
        <EmptyState title={prediction.status_label}>{prediction.reason}</EmptyState>
      ) : (
        <>
          <div className="prediction-headline">
            <span className={`badge badge-${LEVEL_TONE[prediction.level ?? ""] ?? "no_data"}`}>
              <span className="dot" aria-hidden />
              {prediction.level_label}
            </span>
            {prediction.prediction_text && <strong>{prediction.prediction_text}</strong>}
          </div>
          {prediction.percentile != null && prediction.level !== "insufficient_data" && (
            <div className="percentile-box">
              <span className="percentile-value">Percentil {prediction.percentile}</span>
              <p>{prediction.percentile_text}</p>
              {prediction.percentile_note && <p className="percentile-note">{prediction.percentile_note}</p>}
            </div>
          )}
          <dl className="facts prediction-facts">
            <div className="fact">
              <dt>Horizonte</dt>
              <dd>{horizonText(prediction)}</dd>
            </div>
            {prediction.data_coverage_label && (
              <div className="fact">
                <dt>Cobertura de datos</dt>
                <dd>{prediction.data_coverage_label}</dd>
              </div>
            )}
            {prediction.output_date && (
              <div className="fact">
                <dt>Estimación del</dt>
                <dd>{formatDay(prediction.output_date)}</dd>
              </div>
            )}
          </dl>
          {prediction.factors.length > 0 && prediction.level !== "insufficient_data" && (
            <>
              <h3>Qué está influyendo en esta estimación</h3>
              <ul className="factor-list">
                {prediction.factors.map((factor) => (
                  <li key={factor.label}>
                    <span className="factor-name">{factor.label}</span>
                    <span className="factor-value">{factor.value_text ?? "—"}</span>
                    <span className={factor.direction === "up" ? "factor-up" : "factor-down"}>
                      {factor.direction === "up" ? "↑" : "↓"} {factor.effect_label}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      <p className="prediction-foot">
        {prediction.disclaimer}{" "}
        <Link className="text-link" href="/predictions">
          Cómo funciona este modelo
        </Link>
      </p>
    </div>
  );
}
