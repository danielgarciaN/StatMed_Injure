/**
 * Identidad del jugador: avatar, mapa de posición, estado y seguimiento.
 * Sin datos de ficha (SoccerMon no los tiene) se muestra una silueta neutra y se oculta
 * lo que no existe. Nunca se usan fotos ni posiciones inventadas.
 */
import type { ReactNode } from "react";
import { Info } from "lucide-react";
import { ATTENTION_LABELS, initials } from "@/lib/format";
import type { AttentionLevel, Condition } from "@/types";

const SIZES = { sm: 32, md: 44, lg: 88 } as const;

export function PlayerAvatar({
  name,
  photoUrl,
  size = "md",
}: {
  name: string;
  photoUrl?: string | null;
  size?: keyof typeof SIZES;
}) {
  const pixels = SIZES[size];
  if (photoUrl)
    return (
      // Foto aportada por el club (URL arbitraria): <img> simple, sin optimizador.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        className={`avatar avatar-${size}`}
        src={photoUrl}
        alt={name}
        width={pixels}
        height={pixels}
      />
    );
  return (
    <span className={`avatar avatar-${size} avatar-fallback`} role="img" aria-label={name}>
      <svg viewBox="0 0 64 64" aria-hidden>
        <circle cx="32" cy="24" r="12" />
        <path d="M10 60c2-13 11-20 22-20s20 7 22 20z" />
      </svg>
      {size === "lg" && <span className="avatar-initials">{initials(name)}</span>}
    </span>
  );
}

/** Posición aproximada en un campo (atacando hacia arriba). Solo si se conoce. */
const SPOTS: Record<string, [number, number]> = {
  POR: [50, 92],
  DFC: [50, 76],
  LD: [82, 70],
  LI: [18, 70],
  MCD: [50, 60],
  MC: [50, 48],
  MP: [50, 34],
  EXT: [84, 30],
  DC: [50, 16],
};

export function PositionPitch({ position, label }: { position?: string | null; label?: string | null }) {
  if (!position || !SPOTS[position]) return null;
  const [x, y] = SPOTS[position];
  return (
    <figure className="pitch" aria-label={`Posición: ${label ?? position}`}>
      <svg viewBox="0 0 100 100" aria-hidden>
        <rect x="2" y="2" width="96" height="96" rx="3" className="pitch-field" />
        <line x1="2" y1="50" x2="98" y2="50" className="pitch-line" />
        <circle cx="50" cy="50" r="10" className="pitch-line" />
        <rect x="28" y="84" width="44" height="14" className="pitch-line" />
        <rect x="28" y="2" width="44" height="14" className="pitch-line" />
        <circle cx={x} cy={y} r="5" className="pitch-marker" />
      </svg>
      <figcaption>{label ?? position}</figcaption>
    </figure>
  );
}

/** Nivel de seguimiento (qué revisar). No es una lesión. */
export function FollowUpBadge({ level }: { level: AttentionLevel }) {
  return (
    <span className={`badge badge-${level}`}>
      <span className="dot" aria-hidden />
      {ATTENTION_LABELS[level]}
    </span>
  );
}

/** Estado reportado por el jugador (lo único que SoccerMon registra). */
export function ConditionChip({ condition, label }: { condition: Condition; label: string }) {
  return <span className={`condition-chip condition-${condition}`}>{label}</span>;
}

/** Ayuda contextual: la metodología vive aquí, no en párrafos fijos de la pantalla. */
export function InfoTip({ text }: { text: string }) {
  return (
    <span className="info-tip" tabIndex={0} aria-label={text} data-tip={text}>
      <Info size={14} aria-hidden />
    </span>
  );
}

/** Dato de ficha: solo se pinta si existe. */
export function Fact({ label, children }: { label: string; children: ReactNode }) {
  if (children === null || children === undefined || children === "") return null;
  return (
    <div className="fact">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
