# Conexión

El ciclo de vida de FastAPI abre/cierra un pool psycopg (máximo 5 conexiones).
El repositorio PostgreSQL usa parámetros y nombres de tabla de una allowlist.
Los routers no conocen SQL. SQL y esquema canónico: `database/migrations/`.
No hay ORM ni segundo esquema de modelos que pueda divergir de las migraciones.
Los DTO Pydantic residen en `app/schemas/domain.py`.
