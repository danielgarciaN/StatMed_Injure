# GPS en la recuperación e histórico honesto (iteración 4)

**Prerregistro.** Este documento se escribió y se guardó en un commit **antes** de ejecutar
los experimentos. Las secciones "Resultados" se añaden después, sin cambiar el diseño.

## Contexto

Los dos zips de carga externa (`objective-TeamA-2020.zip`, `objective-TeamB-2020.zip`)
ya están procesados al completo: según el manifiesto, 2.325 + 1.837 ficheros, que dan
4.151 jugador-días con GPS entre el 1-jun y el 13-dic-2020. No hay GPS de 2021 en local.

En la iteración 2 se probó el GPS **para lesión** y no se pudo sacar ninguna conclusión:
84 días positivos y 6 jugadores. **Para recuperación no se ha probado nunca**, y ahí hay
miles de eventos. Además, el histórico de predicción que ve el staff lo calcula hoy el
modelo final, entrenado con todo el periodo, así que **no es honesto**: "predice" días
que ya había visto.

## Experimento 1 · ¿Aporta el GPS a la recuperación prevista?

- **Filas:** filas de recuperación (las mismas reglas de la iteración 3) con sesión GPS
  ese mismo día (`has_gps(t)`). Para dolor muscular son 2.253 filas, 356 positivas y 33
  jugadores.
- **Targets:** los cuatro de recuperación (definición personal z ≤ −1, mañana).
- **Comparación:** XGBoost ajustado dentro de train (`fit_tuned`):
  - **sin GPS:** las 49 variables del modelo de producto (`RECOVERY_FEATURES`);
  - **con GPS:** esas 49, más la carga GPS del día (distancia, distancia por minuto,
    alta velocidad, sprint, número de sprints, aceleraciones, velocidad máxima y minutos
    activos) y las 7 variables GPS de contexto (`GPS_FEATURES`).
  - Mismas filas y mismas particiones. También se informa de la persistencia como
    referencia.
- **Validación temporal:** origen móvil dentro de la ventana GPS, con purga de 1 día.
  Los cortes se fijan por fechas, sin mirar resultados:
  - train ≤ 15-ago → test 16-ago a 20-sep;
  - train ≤ 20-sep → test 21-sep a 25-oct;
  - train ≤ 25-oct → test 26-oct a 31-dic.

  Además, validación por jugador (LOPO).
- **Decisión:** la puerta v2 **sin ningún cambio** (`src/models/quality_gate.py`), con el
  modelo **sin GPS** como referencia:
  - **APPROVED:** el GPS aporta y se propone como variante para los días con GPS.
  - **EXPERIMENTAL o REJECTED:** el producto no cambia.

  Como hoy no hay GPS de 2021, el modelo de producto sigue siendo el de la iteración 3 en
  cualquier caso. El resultado decide si merece la pena integrar el GPS cuando lleguen
  más datos.

## Experimento 2 · Lesión y carga GPS (solo descriptivo)

Dentro de la ventana GPS empiezan 14 de los 40 episodios. Con menos de 20 inicios, **no se
entrena ningún modelo** (regla fijada aquí). Solo se describe la carga GPS de los 7 días
previos a cada inicio observado, comparada con la distribución habitual del propio jugador
(percentil personal), sin contraste de hipótesis.

## Experimento 3 · Histórico honesto (walk-forward)

- **Problema:** las salidas históricas de `model_outputs` las calcula hoy el modelo final,
  que ha visto esos días.
- **Diseño:** reentrenamiento mensual. Para cada mes M, un XGBoost (`fit_tuned`, mismas
  variables y mismo target que el producto) entrenado solo con filas de fecha ≤ inicio(M)
  − 2 días; así la etiqueta de t+1 ya era conocida al empezar el mes. Ese modelo predice
  todos los días de M.
- **Arranque:** un mes solo recibe predicciones si su train tiene ≥ 2.000 filas. Los meses
  anteriores no tienen histórico, y la app lo indica así.
- **Producto:** las filas de recuperación de `model_outputs` pasan a ser las del
  walk-forward. `model_version` identifica el modelo mensual que hizo cada predicción.
  - **Factores:** son los SHAP de ese modelo mensual.
  - **Umbrales de nivel:** siguen siendo los del modelo registrado. Es el único elemento
    calculado con todo el periodo, y queda documentado.
- **Evaluación:** PR-AUC, Recall@10 % y revisiones por acierto del histórico walk-forward
  frente a la persistencia, en las mismas filas, con IC bootstrap por jugador. **No
  modifica el estado de la puerta**, que ya decidió la iteración 3. Solo mide cómo se
  habría comportado el sistema mes a mes y da al staff un histórico creíble.

## Resultados

*(Pendiente: se completa tras la ejecución.)*
