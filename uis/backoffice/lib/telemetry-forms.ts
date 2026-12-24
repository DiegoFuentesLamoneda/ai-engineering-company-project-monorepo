import { track } from "@/lib/telemetry";

/**
 * Formularios empezados y abandonados (form_started, form_abandoned).
 *
 * Lleva la lista de los que están a medias en esta pestaña. La necesitan dos
 * sitios más: cerrar la pestaña y quedarse sin sesión (lib/session-end.ts).
 * Los componentes la usan a través de hooks/useFormTelemetry.ts.
 */

export type FormId =
  | "candidate_create"
  | "candidate_edit"
  | "incident_create"
  | "supplier_create"
  | "inbound_order_create"
  | "outbound_order_create"
  | "profile_edit";

export type AbandonReason = "navigation" | "tab_closed" | "session_expired";

interface OpenForm {
  formId: FormId;
  startedAt: number;
  failedAttempts: number;
}

/** Por la clave de cada componente: el mismo formulario podría estar dos veces. */
const openForms = new Map<string, OpenForm>();
let listening = false;

/** Ha cambiado un campo. Solo cuenta el primero. */
export function formChanged(key: string, formId: FormId): void {
  if (openForms.has(key)) return;
  openForms.set(key, { formId, startedAt: Date.now(), failedAttempts: 0 });
  track("form_started", { form_id: formId });

  if (!listening) {
    listening = true;
    window.addEventListener("pagehide", () => abandonOpenForms("tab_closed"));
  }
}

/** Un envío no ha salido: lo ha frenado el formulario o la API. */
export function formFailed(key: string): void {
  const form = openForms.get(key);
  if (form) form.failedAttempts += 1;
}

export function formCompleted(key: string): void {
  openForms.delete(key);
}

/** Si el formulario no estaba empezado, o ya se completó, no hace nada. */
export function abandonForm(key: string, reason: AbandonReason): void {
  const form = openForms.get(key);
  if (!form) return;
  openForms.delete(key);
  track("form_abandoned", {
    form_id: form.formId,
    reason,
    // Nunca negativo, aunque el reloj del equipo se atrase a mitad.
    duration_seconds: Math.max(0, Math.round((Date.now() - form.startedAt) / 1000)),
    failed_attempts: form.failedAttempts,
  });
}

/** Da por abandonados todos los que estén a medias. Dice si había alguno. */
export function abandonOpenForms(reason: AbandonReason): boolean {
  const keys = [...openForms.keys()];
  for (const key of keys) abandonForm(key, reason);
  return keys.length > 0;
}
