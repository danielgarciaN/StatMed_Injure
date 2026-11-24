# ruff: noqa: E501  (las cadenas son el código de las celdas del notebook)
"""Genera y ejecuta notebooks/03_models/modelos_y_evaluacion.ipynb.

El notebook NO reentrena: lee los resultados guardados por ``python -m src.models.train``
y ``python -m src.evaluation.thresholds`` y los explica. Se lee en segundos.
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "notebooks" / "03_models" / "modelos_y_evaluacion.ipynb"

md, code = nbformat.v4.new_markdown_cell, nbformat.v4.new_code_cell

cells = [
    md(
        "# 03 · Modelos y evaluación (Entrega 03)\n\n"
        "Lectura de los resultados del experimento (`src/models/train.py`). **Aquí no se "
        "entrena nada**: la lógica reproducible está en `src/`.\n\n"
        "**Problema:** con el histórico de monitorización hasta el día *t*, ordenar a los "
        "jugadores según la probabilidad de que empiece un episodio de molestias en "
        "(*t*, *t*+7]. Fuente: Gold (`data/gold/player_days.parquet`) + features."
    ),
    code(
        "import sys, json\n"
        "from pathlib import Path\n"
        "ROOT = Path.cwd()\n"
        "while not (ROOT / 'pyproject.toml').exists():\n"
        "    ROOT = ROOT.parent\n"
        "sys.path.insert(0, str(ROOT))\n"
        "import numpy as np, pandas as pd, matplotlib.pyplot as plt\n"
        "from sklearn.metrics import precision_recall_curve\n"
        "pd.set_option('display.width', 180); pd.set_option('display.max_columns', 20)\n"
        "plt.rcParams.update({'figure.figsize': (9, 4), 'axes.spines.top': False, "
        "'axes.spines.right': False})\n"
        "RES = ROOT / 'models' / 'results'\n"
        "S = json.loads((RES / 'summary.json').read_text(encoding='utf-8'))\n"
        "pd.Series(S['primary']['dataset'])"
    ),
    md("## 1. Variables: datos que faltan y redundancia (solo periodo de entrenamiento)"),
    code(
        "fa = S['feature_analysis']\n"
        "print('Periodo:', fa['period'], '· filas:', fa['rows'])\n"
        "display(pd.Series(fa['missing_share'], name='% sin dato').sort_values(ascending=False).head(12))\n"
        "pd.DataFrame(fa['redundant_pairs'])"
    ),
    md("## 2. ¿Qué horizonte? (validación temporal, PR-AUC)"),
    code(
        "rows = []\n"
        "blocks = {S['horizon_days']: (S['primary']['dataset'], S['primary']['rolling_origin']['metrics'])}\n"
        "for k, b in S['other_horizons'].items():\n"
        "    blocks[int(k[1:])] = (b['dataset'], b['rolling_origin'])\n"
        "for h, (d, m) in sorted(blocks.items()):\n"
        "    rows.append({'horizonte': h, 'positivos': d['positives'], 'prevalencia': round(d['prevalence'], 4),\n"
        "                 **{n: round(v['pr_auc'], 3) for n, v in m.items()}})\n"
        "pd.DataFrame(rows).set_index('horizonte')"
    ),
    md("## 3. Comparación principal (k = 7) · baselines vs modelos"),
    code(
        "rows = []\n"
        "for scheme, label in S['schemes'].items():\n"
        "    block = S['primary'][scheme]\n"
        "    for cand, m in block['metrics'].items():\n"
        "        b = block['bootstrap'][cand]\n"
        "        c = S['confusion_top'][scheme][cand]\n"
        "        rows.append({'validación': label.split(' (')[0], 'candidato': cand,\n"
        "                     'PR-AUC': round(m['pr_auc'], 3), 'IC95': [round(x, 3) for x in b['pr_auc_ci95']],\n"
        "                     'ROC-AUC': round(m['roc_auc'], 2), 'precisión@10%': c['precision'],\n"
        "                     'recall@10%': c['recall'], 'F1@10%': c['f1'],\n"
        "                     'dif. vs baseline IC95': [round(x, 3) for x in b['diff_vs_reference_ci95']]})\n"
        "pd.DataFrame(rows)"
    ),
    code(
        "fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)\n"
        "show = ['baseline_lesion_reciente', 'regresion_logistica', 'random_forest', 'xgboost']\n"
        "colors = ['#6b7280', '#017cbf', '#0b2a45', '#d99a1e']\n"
        "for ax, scheme in zip(axes, S['schemes']):\n"
        "    p = pd.read_parquet(RES / f'predictions_{scheme}.parquet')\n"
        "    for name, c in zip(show, colors):\n"
        "        prec, rec, _ = precision_recall_curve(p['target'], p[name])\n"
        "        ax.plot(rec, prec, color=c, label=name)\n"
        "    ax.axhline(p['target'].mean(), color='#5d6f84', ls='--', lw=1, label='prevalencia')\n"
        "    ax.set_title(S['schemes'][scheme], loc='left', fontsize=10); ax.set_xlabel('Recall')\n"
        "axes[0].set_ylabel('Precisión'); axes[1].legend(fontsize=8); plt.tight_layout()"
    ),
    md("## 4. Matriz de confusión revisando el 10 % con mayor puntuación (validación temporal)"),
    code(
        "pd.DataFrame(S['confusion_top']['rolling_origin']).T[['tp', 'fp', 'fn', 'tn', 'precision', 'recall', 'f1']]"
    ),
    md("## 5. ¿Aporta el GPS? (mismas filas con cobertura GPS, con y sin features GPS)"),
    code(
        "g = S['gps_experiment']\n"
        "print(g.get('dataset'))\n"
        "pd.DataFrame({k: {f'{s}:{m}': v for s, block in d.items() for m, v in block.items()} "
        "for k, d in g.get('feature_sets', {}).items()})"
    ),
    md("## 6. Sensibilidad: ¿de dónde sale la señal?"),
    code(
        "pd.DataFrame({k: {f'{s}:{m}': v for s, b in d.items() for m, v in b.items()} for k, d in S['sensitivity'].items()})"
    ),
    md("## 7. Análisis de errores"),
    code(
        "best = S['best_model']\n"
        "eb = S['error_breakdown'][best]\n"
        "for key in ('by_questionnaire_missingness', 'by_history_length', 'by_prior_injury'):\n"
        "    print(key); display(pd.DataFrame(eb[key]).T)\n"
        "pd.DataFrame(eb['players_with_positives'])"
    ),
    code("pd.DataFrame(S['error_analysis']['rolling_origin']).T"),
    code("S['severity_recall']"),
    md("## 8. Explicabilidad: coeficientes (regresión logística) y SHAP (XGBoost)"),
    code(
        "display(pd.DataFrame(S['explainability']['logistic_coefficients']))\n"
        "pd.DataFrame(S['explainability']['xgboost_mean_abs_shap'])"
    ),
    md("## 9. Selección multicriterio, puerta de calidad y registro"),
    code(
        "print('Pesos:', S['selection_weights'])\n"
        "display(pd.DataFrame(S['selection_matrix']).T.sort_values('total', ascending=False))\n"
        "print('Modelos que pasan la puerta:', S['quality_gate']['models_passing'])\n"
        "print('¿Se muestra en el producto?', S['shown_in_product'])\n"
        "S['registry']"
    ),
]

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
TARGET.parent.mkdir(parents=True, exist_ok=True)
NotebookClient(nb, timeout=600, resources={"metadata": {"path": str(TARGET.parent)}}).execute()
nbformat.write(nb, TARGET)
print(f"Notebook ejecutado -> {TARGET.relative_to(ROOT)}")
