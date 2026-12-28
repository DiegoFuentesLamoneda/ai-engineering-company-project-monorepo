import { clearToken, getToken } from "@/lib/session";
import { track } from "@/lib/telemetry";
import { abandonOpenForms } from "@/lib/telemetry-forms";
import { currentScreen } from "@/lib/telemetry-routes";

/**
 * Cierra una sesión que ha terminado sin que la persona lo pidiera.
 *
 * Primero se apuntan los eventos y después se borra el token: al borrarlo se
 * pierde el identificador de sesión, y no se sabría de cuál hablan.
 *
 * Vive fuera de lib/session.ts porque lib/telemetry.ts lee de allí: juntos se
 * importarían en círculo.
 */
export function endSession(trigger: "token_expired" | "rejected_by_api"): void {
  // Varias peticiones a la vez reciben cada una su 401: la sesión acaba una vez.
  if (getToken() === null) return;

  const hadOpenForm = abandonOpenForms("session_expired");
  track("session_expired", { trigger, route: currentScreen(), had_open_form: hadOpenForm });
  clearToken();
}
