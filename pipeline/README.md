# Pipeline independiente de FastAPI

```powershell
.\.venv\Scripts\python -m pipeline.run_pipeline
.\.venv\Scripts\python -m pipeline.run_pipeline --input ruta/al/canonico.json --load
```

Sin `--load` produce los archivos locales, sin modificar la base. `--load` requiere
`PIPELINE_DATABASE_URL` y carga toda la ejecución en una transacción. Las rutas se
resuelven desde el repositorio, no desde el directorio de trabajo.

1. **Extract:** interfaz `Extractor.extract() -> bytes`. El conector JSON funcional
   obtiene el original y Bronze conserva exactamente sus bytes.
2. **Transform:** pandas crea tablas canónicas, normaliza UUID/fechas y comprueba
   duplicados y referencias. No rellena ausentes con cero ni elimina filas silenciosamente.
   Las constraints SQL son la validación final antes de confirmar una carga.
3. **Features:** punto de extensión `build_gold`; actualmente copia Silver. No
   calcula umbrales, alertas, estadísticas arbitrarias ni transformaciones ML.
4. **Load:** inserta/actualiza por UUID estable y orden de dependencias. El conector
   debe mantener esos UUID entre ejecuciones; no regenerarlos aleatoriamente.

Cada ejecución tiene directorio independiente, hash SHA256 del origen, versión,
timestamps y manifiesto success/failed. Bronze se conserva incluso si falla la limpieza.
Datos y manifiestos no se versionan en Git. No se imprime contenido ni secretos.

## Añadir una fuente

- CSV: extraer bytes originales; añadir parser con `pd.read_csv` y un mapeo explícito
  de columnas externas a las diez tablas del contrato.
- Excel: conservar el fichero original completo; añadir dependencia `openpyxl` y
  parser `pd.read_excel`, con hojas/unidades documentadas.
- API: preservar respuesta original y metadatos de extracción; credenciales mediante
  entorno, paginación, reintentos limitados y límites del proveedor.
- Dataset científico: registrar licencia, referencia/versión y limitaciones de uso.
- Club: separar identificación de jugadores, pseudonimizar antes de cargar el
  contrato y acordar diccionario, unidades, zona horaria y política de acceso.

Estos conectores no están implementados porque aún no conocemos los datasets.
El ejemplo ejecutable es JSON canónico; no debe pasarse un CSV directamente a ese CLI.
Cambiar el extractor/parser conserva las fases y el contrato Gold, sin cambiar la API.

## Preparación para análisis y ML

Definir cohortes, calidad, cobertura, unidades y ventanas con el dataset real.
Versionar features y conservar `available_at` para evitar usar datos no disponibles
en el instante simulado. Diseñar validación temporal/por jugador y backtesting
retrospectivo cuando existan eventos fiables. Train/test, scaling e imputación
aprendida vivirán en módulos ML separados. Nunca usar el fixture para resultados.
