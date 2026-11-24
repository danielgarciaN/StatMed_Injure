/**
 * Área de MODELO (separada del seguimiento diario).
 *
 * PredictionPanel: salida del modelo para un jugador. Si no hay modelo aprobado, dice
 * "No disponible todavía" y por qué. Nunca muestra niveles ni factores inventados: los
 * factores vienen de la explicación real del modelo (p. ej. SHAP).
 *
 * ModelInsightsSection: resultados del experimento (puerta de calidad incluida).
 */
import { EmptyState } from "@/components/ui";
import { formatDay, formatNumber } from "@/lib/format";
import type { ModelInsights, PlayerPrediction } from "@/types";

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

export function PredictionPanel({ prediction }: { prediction: PlayerPrediction }) {
  return (
    <div className="prediction">
      <p className="prediction-what">{prediction.what_it_does}</p>
      {!prediction.available ? (
        <EmptyState title={prediction.status_label}>{prediction.reason}</EmptyState>
      ) : (
        <>
          <dl className="facts prediction-facts">
            <div className="fact">
              <dt>Horizonte</dt>
              <dd>{horizonText(prediction)}</dd>
            </div>
            {prediction.target && (
              <div className="fact">
                <dt>Qué estima</dt>
                <dd>{prediction.target}</dd>
              </div>
            )}
            <div className="fact">
              <dt>Nivel estimado</dt>
              <dd>
                <span className={`badge badge-${LEVEL_TONE[prediction.level ?? ""] ?? "no_data"}`}>
                  <span className="dot" aria-hidden />
                  {prediction.level_label}
                </span>
              </dd>
            </div>
            {prediction.percentile != null && (
              <div className="fact">
                <dt>Comparación</dt>
                <dd>Percentil {prediction.percentile} de las predicciones de validación</dd>
              </div>
            )}
            {prediction.data_coverage_label && (
              <div className="fact">
                <dt>Cobertura de datos</dt>
                <dd>{prediction.data_coverage_label}</dd>
              </div>
            )}
            {prediction.output_date && (
              <div className="fact">
                <dt>Última inferencia</dt>
                <dd>{formatDay(prediction.output_date)}</dd>
              </div>
            )}
          </dl>
          {prediction.factors.length > 0 && prediction.level !== "insufficient_data" && (
            <>
              <h3>Factores que más influyen en esta estimación</h3>
              <ul className="factor-list">
                {prediction.factors.map((factor) => (
                  <li key={factor.label}>
                    <span className={factor.direction === "up" ? "factor-up" : "factor-down"}>
                      {factor.direction === "up" ? "↑ empuja hacia arriba" : "↓ empuja hacia abajo"}
                    </span>{" "}
                    {factor.label}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      <p className="prediction-foot">
        {prediction.model_name && `Modelo: ${prediction.model_name}`}
        {prediction.model_version && ` · versión ${prediction.model_version}`} · {prediction.disclaimer}
      </p>
    </div>
  );
}

export function ModelInsightsSection({ insights }: { insights: ModelInsights }) {
  if (!insights.available)
    return <EmptyState title={insights.headline}>{insights.conclusion}</EmptyState>;
  const best = Math.max(...insights.candidates.map((item) => item.pr_auc_temporal));

  return (
    <div className="model">
      <div className={`model-verdict ${insights.shown_in_product ? "is-shown" : "is-hidden"}`}>
        <strong>{insights.headline}</strong>
        <p>{insights.conclusion}</p>
      </div>
      <details className="model-details">
        <summary>Ver comparación de modelos y horizontes</summary>
        {insights.horizons.length > 0 && (
          <div className="table-wrap">
            <table className="table compact">
              <caption>Horizontes evaluados (validación temporal, PR-AUC)</caption>
              <thead>
                <tr>
                  <th>Horizonte</th>
                  <th className="num">Positivos</th>
                  <th>Mejor baseline</th>
                  <th className="num">PR-AUC</th>
                  <th>Mejor modelo</th>
                  <th className="num">PR-AUC</th>
                </tr>
              </thead>
              <tbody>
                {insights.horizons.map((row) => (
                  <tr key={String(row.horizon_days)}>
                    <td>{String(row.horizon_days)} días</td>
                    <td className="num">{row.positives == null ? "—" : formatNumber(Number(row.positives), 0)}</td>
                    <td>{String(row.best_baseline)}</td>
                    <td className="num">{formatNumber(Number(row.best_baseline_pr_auc), 3)}</td>
                    <td>{String(row.best_model)}</td>
                    <td className="num">{formatNumber(Number(row.best_model_pr_auc), 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="model-setup">
          Objetivo: ¿empieza un episodio de molestias en los próximos {insights.horizon_days} días?{" "}
          {formatNumber(insights.rows, 0)} jugador-días evaluados, {formatNumber(insights.positives, 0)}{" "}
          positivos ({formatNumber((insights.prevalence ?? 0) * 100, 1)} %) en{" "}
          {insights.players_with_positives} jugadores.
        </p>
        <div className="table-wrap">
          <table className="table compact">
            <caption>Fuera de entrenamiento. PR-AUC: más alto ordena mejor; su referencia es el % de positivos.</caption>
            <thead>
              <tr>
                <th>Candidato</th>
                <th className="num">Validación temporal</th>
                <th className="num">Intervalo 95 %</th>
                <th className="num">Jugador no visto</th>
                <th className="num">
                  Inicios captados revisando el {formatNumber((insights.top_share ?? 0) * 100, 0)} %
                </th>
              </tr>
            </thead>
            <tbody>
              {insights.candidates.map((item) => (
                <tr key={item.name} className={item.pr_auc_temporal === best ? "is-best" : undefined}>
                  <td>
                    {item.label}
                    {item.name === insights.selected && <small className="tag">elegido</small>}
                  </td>
                  <td className="num">{formatNumber(item.pr_auc_temporal, 3)}</td>
                  <td className="num">
                    {formatNumber(item.pr_auc_temporal_ci[0], 3)} – {formatNumber(item.pr_auc_temporal_ci[1], 3)}
                  </td>
                  <td className="num">{formatNumber(item.pr_auc_by_player, 3)}</td>
                  <td className="num">{formatNumber(item.recall_top_temporal * 100, 0)} %</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="cautions">
          {insights.cautions.map((caution) => (
            <li key={caution}>{caution}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}
