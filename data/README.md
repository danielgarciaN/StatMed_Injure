# Capas locales (ignoradas por Git)

- `bronze/`: originales inmutables por ejecución; no limpiar ni transformar.
- `silver/`: tipos, unidades, claves y valores nulos normalizados.
- `gold/`: contrato de producto listo para cargar en PostgreSQL.
- `samples/`: únicamente fixture sintético revisable y su documentación.

El pipeline crea las carpetas automáticamente. No subir datos reales, incluso anónimos,
notebooks con salidas sensibles, exportaciones SQL ni credenciales al repositorio.
