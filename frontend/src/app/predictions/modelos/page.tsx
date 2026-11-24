/**
 * Predicciones — qué modelos existen, qué intentan predecir, con qué datos, qué devuelven,
 * qué precisión tienen, sus limitaciones y si están disponibles o son experimentales.
 * Lenguaje sencillo delante; las métricas técnicas, detrás de "Ver metodología".
 * Todo el contenido (textos con cifras reales) llega de la API.
 */
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { EmptyState, ErrorState, PageTitle, Section } from "@/components/ui";
import { ModelInsightsSection } from "@/features/model-insights";
import { api, safely } from "@/lib/api";
import type { ModelCard } from "@/types";

export const metadata = { title: "Cómo funcionan los modelos" };

const STATUS_TONE: Record<ModelCard["status"], string> = {
  active: "normal",
  approved: "normal",
  experimental: "attention",
  rejected: "no_data",
  none: "no_data",
};
const KIND_LABEL: Record<ModelCard["kind"], string> = {
  estadistico: "Estadística individual · no es ML",
  machine_learning: "Machine Learning",
};
const LETTER: Record<ModelCard["key"], string> = {
  monitoring: "A",
  recovery: "B",
  readiness: "C",
  injury: "D",
};

function Card({ card }: { card: ModelCard }) {
  return (
    <article
      className={`model-card model-card-${card.key}`}
      id={`modelo-${card.key}`}
    >
      <header>
        <span className="model-card-letter" aria-hidden>
          {LETTER[card.key]}
        </span>
        <div>
          <span
            className={`source-chip ${card.kind === "machine_learning" ? "model" : ""}`}
          >
            {KIND_LABEL[card.kind]}
          </span>
          <h2>{card.title}</h2>
          <p className="model-card-question">{card.question}</p>
        </div>
        <span className={`badge badge-${STATUS_TONE[card.status]}`}>
          <span className="dot" aria-hidden />
          {card.status_label}
        </span>
      </header>
      <dl className="model-card-facts">
        <div>
          <dt>Qué predice</dt>
          <dd>{card.predicts}</dd>
        </div>
        {card.horizon && (
          <div>
            <dt>Horizonte</dt>
            <dd>{card.horizon}</dd>
          </div>
        )}
        <div>
          <dt>Datos que usa</dt>
          <dd>{card.data_used}</dd>
        </div>
        <div>
          <dt>Qué devuelve</dt>
          <dd>{card.output}</dd>
        </div>
        {card.validation_plain && (
          <div>
            <dt>Resultado de la validación</dt>
            <dd>{card.validation_plain}</dd>
          </div>
        )}
        {card.reason && (
          <div>
            <dt>Por qué no se usa</dt>
            <dd>{card.reason}</dd>
          </div>
        )}
      </dl>
      <ul className="cautions">
        {card.limitations.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      {card.methodology.length > 0 && (
        <details className="model-details">
          <summary>Ver metodología</summary>
          <dl className="methodology">
            {card.methodology.map((item) => (
              <div key={item.label}>
                <dt>{item.label}</dt>
                <dd>{item.value}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </article>
  );
}

export default async function PredictionsPage() {
  const [overview, insights] = await Promise.all([
    safely(api.predictions()),
    safely(api.modelInsights()),
  ]);
  if (!overview.data) return <ErrorState message={overview.error} />;
  const { data } = overview;
  return (
    <>
      <Link className="back-link" href="/predictions">
        <ArrowLeft size={16} aria-hidden /> Predicciones
      </Link>
      <PageTitle
        title="Cómo funcionan los modelos"
        question="Qué modelos hay, qué estiman y cuánto podemos fiarnos de ellos"
      />
      <section className="intro-box" aria-labelledby="intro-title">
        <h2 id="intro-title">¿Qué hace esta sección?</h2>
        <p>{data.intro}</p>
      </section>

      <div className="model-cards">
        {data.cards.map((card) => (
          <Card key={card.key} card={card} />
        ))}
      </div>

      <Section title="Cómo leer una predicción">
        <ul className="reading-guide">
          <li>
            <strong>Nivel (Normal / Seguimiento / Atención):</strong> Atención =
            la estimación está entre el 10 % más alto de las generadas en la
            validación; Seguimiento = entre el 25 % más alto.
          </li>
          <li>
            <strong>Percentil:</strong> ordena la estimación frente a todas las
            de validación. Percentil 94 significa «entre el 6 % más alto»,{" "}
            <em>no</em> un 94 % de probabilidad.
          </li>
          <li>
            <strong>Factores:</strong> las variables que más empujan la
            estimación de ese día, con su valor real. «Aumenta la estimación» no
            significa causa.
          </li>
          <li>
            <strong>Cobertura:</strong> con pocos datos recientes se muestra
            «Datos insuficientes» en lugar de un nivel.
          </li>
        </ul>
      </Section>

      {data.gps_note && (
        <Section title="Datos GPS">
          <p>{data.gps_note}</p>
        </Section>
      )}

      <Section title="Experimento del modelo de lesión (avanzado)">
        {insights.data ? (
          <ModelInsightsSection insights={insights.data} />
        ) : (
          <EmptyState title="Sin resultados del experimento">
            {insights.error}
          </EmptyState>
        )}
      </Section>
    </>
  );
}
