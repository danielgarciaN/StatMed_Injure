/** Backtesting: "¿Qué veía el sistema en los 7 días anteriores a esta molestia?" */
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { FollowUpBadge } from "@/components/player";
import { EmptyState, ErrorState, PageTitle, Section } from "@/components/ui";
import { api, safely } from "@/lib/api";
import { formatNumber, formatWeekday, formatDay } from "@/lib/format";

export const metadata = { title: "Antes de una molestia" };

const READINGS: [string, string][] = [
  ["readiness", "Disposición"],
  ["fatigue", "Fatiga"],
  ["soreness", "Dolor muscular"],
  ["sleep_quality", "Sueño"],
];

export default async function BacktestPage({
  searchParams,
}: {
  searchParams: Promise<{ player?: string; episode?: string }>;
}) {
  const { player, episode } = await searchParams;
  if (!player || !episode) return <EmptyState title="Elige una molestia desde el perfil del jugador" />;
  const { data, error } = await safely(api.backtest(player, episode));
  if (!data) return <ErrorState message={error} />;
  const modelApproved = data.model_status === "approved";
  return (
    <>
      <Link className="back-link" href={`/analysis?player=${encodeURIComponent(player)}#lesiones`}>
        <ArrowLeft size={16} aria-hidden /> Perfil del jugador
      </Link>
      <PageTitle
        title="¿Qué veía el sistema?"
        question={`7 días antes de la molestia del ${formatDay(data.onset_date)} · ${data.body_areas.join(", ")} · dolor ${data.severity_label}`}
      />
      <Section title="Seguimiento diario de los 7 días previos" description={data.model_note}>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Día</th>
                <th className="num">Carga (UA)</th>
                {READINGS.map(([, label]) => (
                  <th key={label} className="num">
                    {label}
                  </th>
                ))}
                <th>Señales</th>
                <th>Alerta</th>
                {modelApproved && <th className="num">Percentil modelo</th>}
              </tr>
            </thead>
            <tbody>
              {data.days.map((day) => (
                <tr key={day.date}>
                  <td>{formatWeekday(day.date)}</td>
                  <td className="num">{formatNumber(day.daily_load, 0)}</td>
                  {READINGS.map(([metric]) => (
                    <td key={metric} className="num">
                      {formatNumber(day.readings[metric] ?? null)}
                    </td>
                  ))}
                  <td>{day.signals.length ? day.signals.join(", ") : <span className="muted">—</span>}</td>
                  <td>{day.alert_level ? <FollowUpBadge level={day.alert_level} /> : <span className="muted">—</span>}</td>
                  {modelApproved && <td className="num">{day.model_score_percentile ?? "—"}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </>
  );
}
