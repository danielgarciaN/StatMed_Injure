/** Detalle de una alerta: qué se detectó, con qué datos y desde cuándo. */
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { AlertDetail } from "@/components/alerts";
import { AlertManagement } from "@/features/alert-management";
import { FollowUpBadge, PlayerAvatar } from "@/components/player";
import { ErrorState } from "@/components/ui";
import { api, safely } from "@/lib/api";
import { formatDay } from "@/lib/format";

export const metadata = { title: "Detalle de alerta" };

export default async function AlertPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { data: alert, error } = await safely(api.alert(decodeURIComponent(id)));
  if (!alert) return <ErrorState message={error} />;
  return (
    <>
      <Link className="back-link" href="/alerts">
        <ArrowLeft size={16} aria-hidden /> Alertas
      </Link>
      <header className="alert-detail-head">
        <PlayerAvatar name={alert.player_name} photoUrl={alert.photo_url} size="md" />
        <div>
          <h1>{alert.title}</h1>
          <p>
            <Link className="text-link" href={`/analysis?player=${encodeURIComponent(alert.player_id)}`}>
              {alert.player_name}
            </Link>
            {alert.position_label && ` · ${alert.position_label}`} · {formatDay(alert.date)} ·{" "}
            {alert.n_signals} {alert.n_signals === 1 ? "cambio detectado" : "cambios detectados"}
          </p>
        </div>
        <div className="alert-detail-badges">
          <FollowUpBadge level={alert.level} />
          <span className={`status-chip status-${alert.status}`}>{alert.status_label}</span>
        </div>
      </header>
      <AlertDetail alert={alert} />
      <AlertManagement alert={alert} />
    </>
  );
}
