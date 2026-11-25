/**
 * Predicciones — herramienta de la mañana: "¿qué jugadores merecen atención según los
 * modelos?". Arriba, cuatro conceptos en una línea; debajo, rankings de los modelos
 * APROBADOS (recuperación y disposición) con filtros. El modelo de lesión se muestra con
 * su estado experimental y sin ranking. La metodología está en /predictions/modelos.
 */
import Link from "next/link";
import { BookOpen } from "lucide-react";
import { ErrorState, PageTitle, Section } from "@/components/ui";
import { RankingTable } from "@/features/prediction-ranking";
import { api, safely } from "@/lib/api";
import { formatDay } from "@/lib/format";
import { dateForTeam } from "@/lib/predictions";
import { getSession } from "@/lib/session";
import type { PredictionRanking, RankingRow } from "@/types";

export const metadata = { title: "Predicciones" };

const CONCEPTS = [
  {
    title: "Seguimiento estadístico",
    text: "Qué está pasando ahora (no es ML).",
    tag: "Estadística",
  },
  {
    title: "Recuperación prevista",
    text: "Cómo podría responder mañana.",
    tag: "ML · validado",
  },
  {
    title: "Disposición prevista",
    text: "Cómo de preparado podría sentirse mañana.",
    tag: "ML · validado",
  },
  {
    title: "Modelo de lesión",
    text: "Investigación experimental sobre lesión futura.",
    tag: "Experimental",
  },
];
const MODELS = [
  { value: "todos", label: "Todos" },
  { value: "recovery", label: "Recuperación" },
  { value: "readiness", label: "Disposición" },
] as const;
const LEVELS = [
  { value: "todos", label: "Todos" },
  { value: "elevated", label: "Atención" },
  { value: "moderate", label: "Seguimiento" },
  { value: "low", label: "Normal" },
  { value: "insufficient_data", label: "Datos insuficientes" },
] as const;
const COVERAGES = [
  { value: "todas", label: "Todas" },
  { value: "high", label: "Alta" },
  { value: "medium", label: "Media" },
  { value: "low", label: "Baja" },
] as const;

type Params = {
  modelo?: string;
  estado?: string;
  cobertura?: string;
  equipo?: string;
};

function filterRows(rows: RankingRow[], estado: string, cobertura: string) {
  return rows.filter(
    (row) =>
      (estado === "todos" || row.level === estado) &&
      (cobertura === "todas" || row.data_coverage === cobertura),
  );
}

function Filter({
  label,
  name,
  options,
  current,
  params,
}: {
  label: string;
  name: keyof Params;
  options: readonly { value: string; label: string }[];
  current: string;
  params: Params;
}) {
  const href = (value: string) => {
    const query = new URLSearchParams(
      Object.entries({ ...params, [name]: value }).filter(([, v]) => v) as [
        string,
        string,
      ][],
    );
    return `/predictions?${query}`;
  };
  return (
    <div className="filter-group">
      <span className="filter-label">{label}</span>
      <nav className="segmented" aria-label={label}>
        {options.map((option) => (
          <Link
            key={option.value}
            href={href(option.value)}
            aria-current={option.value === current ? "true" : undefined}
          >
            {option.label}
          </Link>
        ))}
      </nav>
    </div>
  );
}

function Counts({ ranking }: { ranking: PredictionRanking }) {
  if (!ranking.available) return null;
  const c = ranking.counts;
  return (
    <p className="ranking-counts">
      <strong>{c.elevated ?? 0}</strong> en Atención ·{" "}
      <strong>{c.moderate ?? 0}</strong> en Seguimiento · {c.low ?? 0} Normal ·{" "}
      {c.insufficient_data ?? 0} con datos insuficientes
    </p>
  );
}

export default async function PredictionsPage({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  const [params, session] = await Promise.all([searchParams, getSession()]);
  const modelo = MODELS.some((m) => m.value === params.modelo)
    ? params.modelo!
    : "todos";
  const estado = LEVELS.some((m) => m.value === params.estado)
    ? params.estado!
    : "todos";
  const cobertura = COVERAGES.some((m) => m.value === params.cobertura)
    ? params.cobertura!
    : "todas";
  const team =
    session.teams.find((t) => t.team_id === params.equipo) ?? session.team;
  const date = dateForTeam(team, session);
  const [recovery, readiness, injury] = await Promise.all([
    safely(api.predictionRanking(team.team_id, date, "recovery")),
    safely(api.predictionRanking(team.team_id, date, "readiness")),
    safely(api.predictionRanking(team.team_id, date, "injury")),
  ]);
  const teamOptions = session.teams.map((t) => ({
    value: t.team_id,
    label: t.name,
  }));
  const current = { ...params, equipo: team.team_id };

  return (
    <>
      <PageTitle
        title="Predicciones"
        question={`¿Qué jugadores merecen atención según los modelos? · ${team.name} · ${formatDay(date)}`}
      >
        <Link className="button secondary" href="/predictions/modelos">
          <BookOpen size={16} aria-hidden /> Cómo funcionan los modelos
        </Link>
      </PageTitle>

      <div className="concepts">
        {CONCEPTS.map((concept) => (
          <article key={concept.title} className="concept">
            <span className="concept-tag">{concept.tag}</span>
            <strong>{concept.title}</strong>
            <span>{concept.text}</span>
          </article>
        ))}
      </div>

      <div className="filters">
        <Filter
          label="Equipo"
          name="equipo"
          options={teamOptions}
          current={team.team_id}
          params={current}
        />
        <Filter
          label="Modelo"
          name="modelo"
          options={MODELS}
          current={modelo}
          params={current}
        />
        <Filter
          label="Resultado"
          name="estado"
          options={LEVELS}
          current={estado}
          params={current}
        />
        <Filter
          label="Cobertura"
          name="cobertura"
          options={COVERAGES}
          current={cobertura}
          params={current}
        />
        <p className="filter-note">
          La fecha se cambia arriba, en «Fecha de consulta». Las estimaciones
          son para el día siguiente.
        </p>
      </div>

      {(modelo === "todos" || modelo === "recovery") && (
        <Section
          id="recuperacion"
          title="Recuperación prevista · mañana"
          description="¿Puede presentar mañana más dolor muscular de lo habitual para él?"
          help="El modelo analiza cómo ha respondido el jugador anteriormente a cargas y estados similares e intenta anticipar si mañana puede presentar mayor dolor muscular de lo habitual. Orden: Atención, Seguimiento, Normal; dentro de cada nivel, por percentil."
        >
          {recovery.data ? (
            <>
              <Counts ranking={recovery.data} />
              <RankingTable
                ranking={recovery.data}
                rows={filterRows(recovery.data.rows, estado, cobertura)}
              />
            </>
          ) : (
            <ErrorState message={recovery.error} />
          )}
        </Section>
      )}

      {(modelo === "todos" || modelo === "readiness") && (
        <Section
          id="disposicion"
          title="Disposición prevista · mañana"
          description="¿Puede sentirse mañana menos preparado para entrenar de lo habitual para él? No es una predicción de lesión."
          help="El modelo combina bienestar, carga reciente y GPS para estimar cómo de preparado puede sentirse el jugador mañana. Solo estima días con cuestionario y sesión GPS."
        >
          {readiness.data ? (
            <>
              <Counts ranking={readiness.data} />
              <RankingTable
                ranking={readiness.data}
                rows={filterRows(readiness.data.rows, estado, cobertura)}
              />
            </>
          ) : (
            <ErrorState message={readiness.error} />
          )}
        </Section>
      )}

      <Section id="lesion" title="Modelo de lesión">
        <div className="injury-status">
          <span className="badge badge-no_data">
            <span className="dot" aria-hidden />
            {injury.data?.status_label ?? "Experimental"}
          </span>
          <p>
            Estamos investigando si los patrones recientes permiten anticipar
            lesiones. {injury.data?.reason}
          </p>
          <Link className="text-link" href="/predictions/modelos#modelo-injury">
            Ver investigación
          </Link>
        </div>
      </Section>
    </>
  );
}
