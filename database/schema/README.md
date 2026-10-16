# Modelo relacional

Fuente canónica: `../migrations/20261016185359_initial_statmed_schema.sql`.
Diez tablas en public. IDs UUID, claves foráneas restrictivas (sin borrado en cascada),
created_at/updated_at timestamptz y triggers de actualización. Tablas de observaciones
indexadas por jugador/fecha; índice parcial para alertas pendientes e índices de FK.

```mermaid
erDiagram
  data_sources ||--o{ players : identifies
  data_sources ||--o{ sessions : provides
  players ||--o{ player_session_metrics : records
  sessions ||--o{ player_session_metrics : contains
  players ||--o{ wellness : reports
  players ||--o{ availability : has
  players ||--o{ injuries : records
  players ||--o{ physical_tests : performs
  players ||--o{ alerts : receives
  players ||--o{ derived_metrics : summarizes
  data_sources ||--o{ player_session_metrics : originates
  data_sources ||--o{ wellness : originates
  data_sources ||--o{ availability : originates
  data_sources ||--o{ injuries : originates
  data_sources ||--o{ physical_tests : originates
  data_sources ||--o{ alerts : originates
  data_sources ||--o{ derived_metrics : originates
  players {
    uuid id PK
    uuid source_id FK
    text external_id
    text display_name
    text position
    boolean active
  }
  sessions {
    uuid id PK
    uuid source_id FK
    date date
    text session_type
  }
  player_session_metrics {
    uuid id PK
    uuid player_id FK
    uuid session_id FK
    float session_rpe
  }
  derived_metrics {
    uuid id PK
    uuid player_id FK
    text metric
    float value
    date window_start
    date window_end
    timestamptz available_at
    text computation_version
  }
```

| Entidad | Clave natural / reglas |
|---|---|
| data_sources | nombre único; kind: synthetic, club, open_science |
| players | source_id + external_id; nombre/código anónimo permitido |
| sessions | source_id + external_id; varias sesiones por día permitidas |
| player_session_metrics | player_id + session_id; todas las medidas nullable |
| wellness | player_id + date; escala sin rango impuesto, anotada en scale_name |
| availability | player_id + date; cinco estados documentados |
| injuries | fin >= inicio; days_lost no negativo, sin derivación clínica |
| physical_tests | tipo, valor, unidad y protocolo; permite varios intentos |
| alerts | estado pendiente sin reviewed_at; revisada/descartada con reviewed_at |
| derived_metrics | jugador + fecha + métrica + ventana + versión; parámetros JSON |

No se guardan columnas específicas de cada proveedor en la API. El adaptador de
origen convierte nombres/unidades y documenta valores ausentes. Si se necesita una
nueva variable, se añade mediante migración compatible y DTO versionado.
Los registros pueden tener distinto origen que el jugador (p.ej. proveedor GPS);
el conector debe resolver la identidad explícitamente, nunca por nombre real.
