import { track } from "@/lib/telemetry";
import { currentScreen } from "@/lib/telemetry-routes";

/**
 * Errores que nadie ha gestionado (frontend_error_captured).
 *
 * El mensaje y la traza no salen del navegador: pueden llevar datos de la
 * pantalla, como el nombre de un candidato. En su lugar viaja una huella, que
 * es igual para el mismo fallo en la misma línea y permite contar repeticiones.
 */

type ErrorSource = "render" | "window_error" | "unhandled_rejection";

const SAME_ERROR_INTERVAL_MS = 60_000;
const MAX_PER_PAGE_LOAD = 20;

const lastSeen = new Map<string, number>();
let sent = 0;

/** `position` es "archivo:línea:columna", para cuando no hay traza. */
export async function captureError(source: ErrorSource, error: unknown, position = ""): Promise<void> {
  try {
    // La pantalla se lee antes de esperar a la huella: podría cambiar.
    const route = currentScreen();
    const name = errorName(error);
    const fingerprint = await sha256(`${name}|${firstFrame(error) ?? withoutOrigin(position)}`);

    const now = Date.now();
    if (now - (lastSeen.get(fingerprint) ?? -Infinity) < SAME_ERROR_INTERVAL_MS) return;
    if (sent >= MAX_PER_PAGE_LOAD) return;
    lastSeen.set(fingerprint, now);
    sent += 1;

    const digest = digestOf(error);
    track("frontend_error_captured", {
      source,
      route,
      error_name: name,
      fingerprint,
      ...(digest ? { digest } : {}),
    });
  } catch {
    // Un fallo aquí sería otro error sin gestionar, y volvería a entrar.
  }
}

/** La clase del error. Se puede lanzar cualquier cosa, no solo un Error. */
function errorName(error: unknown): string {
  const name = error instanceof Error ? error.name : "UnknownError";
  return /^[A-Za-z_][A-Za-z0-9_.]{0,79}$/.test(name) ? name : "UnknownError";
}

/** "archivo:línea:columna" de la primera línea de la traza. */
function firstFrame(error: unknown): string | null {
  if (!(error instanceof Error) || !error.stack) return null;
  // Chrome empieza la traza repitiendo el mensaje: fuera.
  const frames = error.stack.replace(error.message, "");
  const match = frames.match(/(?:https?|webpack-internal|file):\/\/[^\s)]+:\d+:\d+/);
  return match ? withoutOrigin(match[0]) : null;
}

/** Sin dominio ni query: el mismo fallo da la misma huella en local y en producción. */
function withoutOrigin(position: string): string {
  return position.replace(/^[a-z-]+:\/\/[^/]*/, "").replace(/\?[^:]*/, "");
}

/** El código con el que Next.js registra en el servidor un error del servidor. */
function digestOf(error: unknown): string | null {
  if (typeof error !== "object" || error === null || !("digest" in error)) return null;
  const { digest } = error;
  return typeof digest === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(digest) ? digest : null;
}

async function sha256(text: string): Promise<string> {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");
}
