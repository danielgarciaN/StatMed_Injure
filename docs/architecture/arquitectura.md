# Arquitectura

Filosofía: **problema → datos → tecnología**. Cada pieza existe porque el producto la necesita.

## 1. Visión general

```mermaid
flowchart LR
    Z[("Zenodo<br/>SoccerMon subjective.zip")] --> P
    subgraph P["Pipeline Python · un comando"]
        direction LR
        B[Bronze<br/>copia intacta + manifiesto] --> S[Silver<br/>limpio y tidy]
        S --> G[Gold<br/>jugadora-día]
        G --> F[Features<br/>métricas derivadas]
        F --> M[Señales y alertas]
    end
    G -.-> ML[Experimento ML<br/>baselines + modelos]
    F -.-> ML
    M --> DB[("Supabase<br/>Postgres + RLS")]
    ML -->|solo métricas| DB
    DB --> API[FastAPI<br/>rol de solo lectura]
    API --> WEB[Next.js<br/>render en servidor]
    WEB --> U((Staff:<br/>fisio, PF, médico))
```

- El **frontend no sabe de dónde vienen los datos**: solo conoce el contrato de la API.
- El **navegador nunca habla con la API ni con Supabase**: las páginas se renderizan en el
  servidor de Next.js, que llama a FastAPI con un token.
- El **ML es un experimento lateral**: consume Gold/Features y solo publica métricas.
  Nunca escribe en Silver/Gold.

## 2. Flujo de datos y separación de conceptos

```mermaid
flowchart TD
    A["Datos (Gold)<br/>player_days · training_sessions · injury_episodes"] --> B["Métricas derivadas<br/>player_features<br/>(ventanas 7/28/42 d, valor habitual)"]
    B --> C["Señales · signals<br/>un indicador fuera de lo habitual"]
    C --> D["Alertas · alerts<br/>una por jugadora-día, con nivel y texto"]
    A --> E["Salidas de modelo · model_runs<br/>solo si supera la puerta de calidad"]
    B --> E
```

`alert_level` **no existe en el dataset**: lo genera la aplicación. Los nombres de tablas,
módulos y endpoints mantienen esta separación.

## 3. Generación de alertas

```mermaid
flowchart TD
    V[Valor de hoy de la jugadora] --> H{¿Tiene referencia?<br/>≥ 10 respuestas en<br/>sus 28 días previos}
    H -- No --> N[Sin señal:<br/>'sin referencia suficiente']
    H -- Sí --> R[Valor habitual = media<br/>Variación personal = desviación<br/>con suelo mínimo]
    R --> Q{¿Peor que lo habitual<br/>en más de 2 variaciones?}
    Q -- No --> OK[Dentro de lo esperado]
    Q -- Sí --> S[Señal de ATENCIÓN]
    S --> P{¿Más de 3 variaciones,<br/>3 respuestas seguidas<br/>o ≥ 3 señales el mismo día?}
    P -- Sí --> PR[PRIORIDAD]
    P -- No --> AT[ATENCIÓN]
    C[Molestia o enfermedad<br/>reportada por la jugadora] --> AL
    PR --> AL[Alerta del día:<br/>qué, desde cuándo, actual,<br/>habitual y contexto]
    AT --> AL
```

## 4. Modelo de datos (Supabase)

```mermaid
erDiagram
    teams ||--o{ players : tiene
    players ||--o{ player_days : "un registro por día"
    players ||--o{ training_sessions : realiza
    players ||--o{ player_features : "métricas derivadas"
    players ||--o{ injury_episodes : sufre
    players ||--o{ signals : genera
    players ||--o{ alerts : recibe
    player_days ||--|| player_features : "misma clave"
    alerts ||--|{ signals : "agrupa (jugadora, fecha)"

    teams { text team_id PK
            text name }
    players { text player_id PK
              text team_id FK
              text player_code
              date first_date
              date last_date
              float wellness_adherence }
    player_days { text player_id PK
                  date date PK
                  float daily_load
                  float fatigue
                  float readiness
                  bool wellness_reported
                  bool in_injury_episode
                  bool injury_onset }
    training_sessions { text player_id PK
                        date date PK
                        int session_number PK
                        float rpe
                        float duration_min
                        float srpe }
    player_features { text player_id PK
                      date date PK
                      float load_7d_sum
                      float acwr
                      float fatigue_usual
                      float fatigue_z }
    injury_episodes { text episode_id PK
                      text player_id FK
                      date start_date
                      date end_date
                      text body_areas
                      text max_severity }
    signals { bigint id PK
              text player_id FK
              date date
              text signal_type
              text metric
              text level
              text explanation }
    alerts { text alert_id PK
             text player_id FK
             date date
             text level
             text title
             text explanation }
    data_dictionary { text table_name PK
                      text column_name PK
                      text description }
    pipeline_runs { bigint run_id PK
                    jsonb summary }
    model_runs { bigint run_id PK
                 bool shown_in_product
                 jsonb summary }
```

Seguridad: **RLS activado en las 11 tablas**. Dos roles propios: `statmed_api` (solo
`SELECT`, lo usa FastAPI) y `statmed_pipeline` (escritura, lo usa la carga). Los roles
públicos de Supabase (`anon`, `authenticated`) no tienen acceso. Migración versionada en
[`supabase/migrations/`](../../supabase/migrations/).

## 5. Flujo de trabajo de ML

```mermaid
flowchart TD
    G[Gold + Features] --> T["Target: ¿empieza un episodio<br/>en los próximos 7 días?"]
    T --> RS["Conjunto en riesgo:<br/>fuera de episodio, ≥ 28 días de histórico,<br/>7 días siguientes observados"]
    RS --> V1[Validación temporal<br/>origen móvil, 3 semestres, con purga]
    RS --> V2[Validación por jugadora<br/>leave-one-player-out]
    V1 --> C[4 baselines + 3 modelos<br/>mismas filas, variables y métricas]
    V2 --> C
    C --> M[PR-AUC, ROC-AUC, Brier,<br/>precisión/recall al 10 %, coste]
    M --> BO[Bootstrap por jugadora:<br/>IC 95 % de la diferencia vs mejor baseline]
    BO --> Q{¿IC de la diferencia > 0<br/>en las dos validaciones?}
    Q -- Sí --> SHOW[Model insights:<br/>prioridad de revisión + factores]
    Q -- No --> HIDE["No se muestran puntuaciones.<br/>La app usa la monitorización<br/>(resultado actual)"]
```

## 6. Despliegue

```mermaid
flowchart LR
    GH[GitHub<br/>danielgarciaN/StatMed_Injure] -->|push| CI[GitHub Actions<br/>lint + tests + build]
    GH -->|push a master| V
    subgraph V[Vercel · un proyecto, dos servicios]
        FE[frontend/ · Next.js]
        BE[backend/ · FastAPI en función Python]
        FE -->|BACKEND_INTERNAL_URL + token| BE
    end
    BE -->|DATABASE_URL · rol statmed_api| SB[(Supabase · eu-west-3)]
    LOCAL[Equipo local<br/>python -m pipeline.run --load] -->|PIPELINE_DATABASE_URL| SB
```

Detalle y variables: [despliegue.md](despliegue.md).

## 7. Mapa del repositorio (módulos y dependencias)

```mermaid
flowchart TD
    subgraph pipeline["pipeline/run.py (orquesta)"]
    end
    pipeline --> ing[src/ingestion/bronze.py]
    pipeline --> cle[src/cleaning/silver.py]
    pipeline --> tra[src/transformation/gold.py]
    pipeline --> fea[src/features/monitoring_features.py]
    pipeline --> sig[src/monitoring/signals.py]
    pipeline --> ale[src/alerts/build.py]
    pipeline --> sto[src/storage/postgres.py]
    cfg[src/utils/config.py] --> ing & cle & tra & fea
    rules[src/monitoring/config.py] --> sig & ale
    train[src/models/train.py] --> ds[src/models/dataset.py]
    train --> cand[src/models/candidates.py]
    train --> val[src/evaluation/validation.py]
    train --> met[src/evaluation/metrics.py]
    ds --> fea
    sto --> DB[(Supabase)]
    DB --> repo[backend/app/repositories]
    repo --> svc[backend/app/services/monitoring.py]
    svc --> routes[backend/app/api/routes.py]
    routes --> apits[frontend/src/lib/api.ts]
    apits --> pages[frontend/src/app/*: dashboard · players · alerts · analysis]
    pages --> comps[frontend/src/components + features]
```

> Este mapa está hecho en Mermaid para que se versione con el código. El repositorio también
> está conectado a **Graphify**, que indexa la rama `master`: su grafo refleja el código
> nuevo una vez fusionada la rama de trabajo (resumen en [grafo_graphify.md](grafo_graphify.md)).
