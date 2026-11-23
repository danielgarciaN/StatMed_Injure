"""Genera y ejecuta notebooks/03_models/modelos_y_evaluacion.ipynb.

El notebook NO reentrena: lee los resultados guardados por ``python -m src.models.train``
y ``python -m src.evaluation.thresholds`` y los explica. Así se lee en segundos.
"""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "notebooks" / "03_models" / "modelos_y_evaluacion.ipynb"

md, code = nbformat.v4.new_markdown_cell, nbformat.v4.new_code_cell

cells = [
    md(
        "# 03 · Modelos y evaluación\n\n"
        "Lectura de los resultados del experimento de ML (`src/models/train.py`) y del contraste "
        "de umbrales de fisioterapia (`src/evaluation/thresholds.py`). **Aquí no se entrena "
        "nada**: la lógica reproducible está en `src/` y este notebook solo la explica.\n\n"
        "Pregunta: *¿empieza un episodio de molestias en los próximos 7 días?* "
        "(jugadora-día, datos ≤ t)."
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
        "pd.set_option('display.width', 160)\n"
        "plt.rcParams.update({'figure.figsize': (9, 4), 'axes.spines.top': False, "
        "'axes.spines.right': False})\n"
        "RES = ROOT / 'models' / 'results'\n"
        "S = json.loads((RES / 'summary.json').read_text(encoding='utf-8'))\n"
        "T = json.loads((RES / 'thresholds.json').read_text(encoding='utf-8'))\n"
        "S['primary']['dataset']"
    ),
    md(
        "## 1. Datos del experimento\n\n210 positivos en 23.572 jugadora-días (0,9 %), "
        "concentrados en 10 jugadoras y casi todos en el Equipo A. Es un problema de "
        "**eventos raros**: no se usa accuracy, se usa PR-AUC (su referencia es la prevalencia)."
    ),
    md("## 2. Resultados fuera de entrenamiento"),
    code(
        "rows = []\n"
        "for scheme, label in S['schemes'].items():\n"
        "    block = S['primary'][scheme]\n"
        "    for cand, m in block['metrics'].items():\n"
        "        b = block['bootstrap'][cand]\n"
        "        rows.append({'validación': label.split(' (')[0], 'candidato': cand,\n"
        "                     'PR-AUC': round(m['pr_auc'], 3),\n"
        "                     'IC95': [round(x, 3) for x in b['pr_auc_ci95']],\n"
        "                     'ROC-AUC': round(m['roc_auc'], 2),\n"
        "                     'recall@10%': round(m['recall_top'], 2),\n"
        "                     'dif. vs baseline IC95': [round(x, 3) for x in "
        "b['diff_vs_reference_ci95']]})\n"
        "pd.DataFrame(rows)"
    ),
    md(
        "La regresión logística queda algo por encima del baseline *molestia reciente*, pero "
        "**el IC 95 % de la diferencia incluye el 0 en las dos validaciones**."
    ),
    code(
        "fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)\n"
        "show = ['baseline_lesion_reciente', 'baseline_carga_acwr', 'regresion_logistica', "
        "'random_forest']\n"
        "colors = ['#017cbf', '#9aa7b5', '#0b2a45', '#d99a1e']\n"
        "for ax, scheme in zip(axes, S['schemes']):\n"
        "    p = pd.read_parquet(RES / f'predictions_{scheme}.parquet')\n"
        "    for name, c in zip(show, colors):\n"
        "        prec, rec, _ = precision_recall_curve(p['target'], p[name])\n"
        "        ax.plot(rec, prec, color=c, label=name)\n"
        "    ax.axhline(p['target'].mean(), color='#5d6f84', ls='--', lw=1, label='prevalencia')\n"
        "    ax.set_title(S['schemes'][scheme], loc='left', fontsize=10)\n"
        "    ax.set_xlabel('Recall'); ax.set_ylim(0, 0.5)\n"
        "axes[0].set_ylabel('Precisión'); axes[1].legend(fontsize=8)\n"
        "plt.tight_layout()"
    ),
    md("## 3. Sensibilidad: ¿de dónde sale la señal?"),
    code(
        "pd.DataFrame({k: {s: v[s]['regresion_logistica'] for s in v} "
        "for k, v in S['sensitivity'].items()}).T"
    ),
    md(
        "Sin el historial de molestias, la PR-AUC cae a ~0,02–0,04 (casi la prevalencia). "
        "**Carga y bienestar no aportan señal predictiva en estos datos**; lo que ordena es "
        "quién ha tenido molestias antes."
    ),
    md("## 4. Explicabilidad (coeficientes de la regresión logística)"),
    code("pd.DataFrame(S['explainability']['logistic_coefficients'])"),
    md("## 5. Selección y puerta de calidad"),
    code(
        "print('Seleccionado:', S['selected'])\n"
        "print('Modelos que pasan la puerta de calidad:', S['quality_gate']['models_passing'])\n"
        "print('¿Se muestra en el producto?', S['shown_in_product'])\n"
        "pd.DataFrame(S['selection_matrix']).T.sort_values('total', ascending=False)"
    ),
    md(
        "## 6. Umbrales de fisioterapia contrastados con los datos\n\n"
        "Umbrales prácticos (ACWR > 1,5, subida semanal > 15 %, monotonía > 2, sin descanso, "
        "sueño < 7 h…). Riesgo relativo de inicio de molestias en 7 días, con IC 95 % por "
        "bootstrap de jugadoras. Propuesta completa: `docs/methodology/umbrales_fisio.md`."
    ),
    code(
        "t = pd.DataFrame(T['rules'])[['group', 'label', 'share_flagged', 'rate_flagged', "
        "'rate_not_flagged', 'rr', 'rr_ci95']]\n"
        "t.sort_values('rr', ascending=False).round(3)"
    ),
    code("pd.DataFrame(T['recency']).round(4)"),
    md(
        "**Conclusión:** el único factor que separa con claridad es **haber reportado una "
        "molestia en las 2 últimas semanas** (≈ 17–21 % de inicio en 7 días frente a 0,2 % "
        "de quien nunca ha reportado). Los umbrales clásicos de carga (ACWR, subida semanal, "
        "carga alta) no muestran asociación en esta cohorte; se mantienen como contexto, no "
        "como alerta de riesgo."
    ),
]

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
TARGET.parent.mkdir(parents=True, exist_ok=True)
NotebookClient(nb, timeout=300, resources={"metadata": {"path": str(TARGET.parent)}}).execute()
nbformat.write(nb, TARGET)
print(f"Notebook ejecutado -> {TARGET.relative_to(ROOT)}")
