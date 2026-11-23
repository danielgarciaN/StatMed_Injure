/**
 * Model insights. Regla de producto (puerta de calidad): solo se enseñan puntuaciones
 * de modelo si supera al mejor baseline fuera de muestra. Si no, se explica el
 * resultado con honestidad y la app se apoya en la monitorización individual.
 */
import { EmptyState } from "@/components/ui";
import { formatNumber } from "@/lib/format";
import type { ModelInsights } from "@/types";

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
      <p className="model-setup">
        Experimento: estimar si en los próximos {insights.horizon_days} días empieza un episodio
        de molestias. {formatNumber(insights.rows, 0)} jugadora-días evaluados, de los que solo{" "}
        {formatNumber(insights.positives, 0)} son positivos (
        {formatNumber((insights.prevalence ?? 0) * 100, 1)} %), repartidos en{" "}
        {insights.players_with_positives} jugadoras.
      </p>
      <div className="table-wrap">
        <table className="table compact">
          <caption>
            Comparación fuera de entrenamiento. Precisión media (PR-AUC): cuanto más alta, mejor
            ordena; su valor de referencia es el porcentaje de positivos.
          </caption>
          <thead>
            <tr>
              <th>Candidato</th>
              <th className="num">Validación temporal</th>
              <th className="num">Intervalo 95 %</th>
              <th className="num">Jugadora no vista</th>
              <th className="num">Inicios captados revisando el {formatNumber((insights.top_share ?? 0) * 100, 0)} %</th>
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
    </div>
  );
}
