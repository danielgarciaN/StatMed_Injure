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

export function PredictionPanel({ prediction }: { prediction: PlayerPrediction }) {
  if (!prediction.available)
    return <EmptyState title={prediction.status_label}>{prediction.reason}</EmptyState>;
  return (
    <div className="prediction">
      <dl className="facts">
        <div className="fact">
          <dt>Nivel estimado</dt>
          <dd>{prediction.level_label}</dd>
        </div>
        <div className="fact">
          <dt>Horizonte</dt>
          <dd>Próximos {prediction.horizon_days} días</dd>
        </div>
        {prediction.output_date && (
          <div className="fact">
            <dt>Última actualización</dt>
            <dd>{formatDay(prediction.output_date)}</dd>
          </div>
        )}
        <div className="fact">
          <dt>Modelo</dt>
          <dd>{prediction.model_version}</dd>
        </div>
      </dl>
      {prediction.factors.length > 0 && (
        <>
          <h3>Factores asociados</h3>
          <ul className="factor-list">
            {prediction.factors.map((factor) => (
              <li key={factor.label}>
                {factor.label} <span className="muted">{factor.contribution > 0 ? "↑" : "↓"}</span>
              </li>
            ))}
          </ul>
        </>
      )}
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
        <summary>Ver comparación de modelos</summary>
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
