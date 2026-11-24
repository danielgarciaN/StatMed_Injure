"use server";
/** Registro de una actuación MANUAL del staff sobre una alerta (solo inserción). */
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

const STATUSES = ["pending", "in_follow_up", "resolved", "dismissed"] as const;
type Status = (typeof STATUSES)[number];

export type ActionState = { error?: string; ok?: boolean };

export async function recordAlertAction(
  alertId: string,
  _previous: ActionState,
  form: FormData,
): Promise<ActionState> {
  const status = String(form.get("status") ?? "") as Status;
  const author = String(form.get("author") ?? "").trim();
  const action = String(form.get("action") ?? "").trim();
  const note = String(form.get("note") ?? "").trim();
  if (!STATUSES.includes(status)) return { error: "Elige un estado válido." };
  if (!author) return { error: "Indica quién registra la actuación." };
  if (author.length > 80 || action.length > 200 || note.length > 2000)
    return { error: "Texto demasiado largo." };
  try {
    await api.addAlertAction(alertId, {
      status,
      author,
      action: action || null,
      note: note || null,
    });
  } catch {
    return { error: "No se pudo guardar. Comprueba la conexión con la API." };
  }
  revalidatePath(`/alerts/${encodeURIComponent(alertId)}`);
  revalidatePath("/alerts");
  return { ok: true };
}
