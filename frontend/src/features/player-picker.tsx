"use client";
import { useRouter } from "next/navigation";
import { ATTENTION_LABELS } from "@/lib/format";
import type { PlayerSummary } from "@/types";

export function PlayerPicker({ players, selected }: { players: PlayerSummary[]; selected: string }) {
  const router = useRouter();
  const ordered = [...players].sort((a, b) => a.player_code.localeCompare(b.player_code));
  return (
    <label className="picker">
      Jugadora
      <select
        value={selected}
        onChange={(event) =>
          router.push(`/analysis?player=${encodeURIComponent(event.target.value)}`)
        }
      >
        {ordered.map((player) => (
          <option key={player.player_id} value={player.player_id}>
            {player.player_name}
            {player.attention_level !== "normal"
              ? ` · ${ATTENTION_LABELS[player.attention_level]}`
              : ""}
          </option>
        ))}
      </select>
    </label>
  );
}
