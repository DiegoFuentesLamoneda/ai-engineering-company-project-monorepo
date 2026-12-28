/**
 * Telemetría del backoffice: la única puerta de salida de los eventos.
 *
 * Un componente solo llama a track() con el nombre del evento y sus
 * propiedades. El resto (identificadores, hora, cola, envío y reintentos)
 * ocurre aquí. Es la única excepción a "todo fetch pasa por lib/api.ts": con
 * api.ts, un fallo de la telemetría acabaría cerrando la sesión o contándose
 * a sí mismo como un error de red.
 *
 * Dos reglas mandan sobre todo lo demás:
 * - La telemetría no es crítica. track() nunca lanza ni hace esperar, y un
 *   lote que no se puede entregar se descarta.
 * - Sin NEXT_PUBLIC_TELEMETRY_ENDPOINT está apagada.
 */

import { currentRequestId } from "@/lib/request-id";
import { getSessionId, getUserId } from "@/lib/session";
import {
  TELEMETRY_SCHEMA_VERSION,
  type TelemetryBatch,
  type TelemetryEvent,
} from "@/types/telemetry";

// Escrito entero: Next sustituye este texto por el valor al compilar.
const ENDPOINT = process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT;

/** Lo máximo que espera un evento en la cola antes de salir. */
const FLUSH_INTERVAL_MS = 10_000;
/** Con tantos eventos, el lote sale sin esperar. La API admite 50. */
const MAX_BATCH_SIZE = 20;
/** Espera antes de cada reintento. Después del último, el lote se descarta. */
const RETRY_DELAYS_MS = [2_000, 4_000, 8_000];
/** Una API que no contesta cuenta como un fallo. */
const REQUEST_TIMEOUT_MS = 10_000;

/** Un lote que falló y espera su próximo intento. */
interface WaitingBatch {
  events: TelemetryEvent[];
  timer: number;
}

let queue: TelemetryEvent[] = [];
let flushTimer: number | null = null;
const waiting = new Set<WaitingBatch>();
let listening = false;

/**
 * El plan los quiere sin usuario: una sesión caducada ya se reconoce por su
 * sessionId, y en un login fallido no se sabe quién lo ha intentado.
 */
const ANONYMOUS_EVENTS = new Set(["session_expired", "login_failed"]);

/**
 * Apunta un evento. Los nombres y las propiedades que admite cada uno están
 * en docs/telemetry/event-schemas.json.
 */
export function track(eventType: string, properties: Record<string, unknown>): void {
  if (!ENDPOINT || typeof window === "undefined") return;

  try {
    // Todo se lee ahora y no al enviar: en diez segundos la persona puede
    // haber cerrado la sesión, o el componente haber cambiado el objeto.
    queue.push({
      eventId: crypto.randomUUID(),
      timestamp: new Date().toISOString(),
      sessionId: getSessionId(),
      userId: ANONYMOUS_EVENTS.has(eventType) ? null : getUserId(),
      event_type: eventType,
      schemaVersion: TELEMETRY_SCHEMA_VERSION,
      requestId: currentRequestId(),
      properties: { ...properties },
    });
    listenToPageHide();

    if (document.visibilityState === "hidden") {
      // La página se está cerrando y el aviso de listenToPageHide puede haber
      // pasado ya. Se espera a que acabe este turno para juntar los eventos
      // que se apunten a la vez.
      queueMicrotask(sendPendingWithBeacon);
    } else if (queue.length >= MAX_BATCH_SIZE) {
      flush();
    } else {
      // El plazo cuenta desde el primer evento de la cola. Si cada evento lo
      // reiniciara, una persona activa no enviaría nada hasta parar.
      flushTimer ??= window.setTimeout(flush, FLUSH_INTERVAL_MS);
    }
  } catch (e) {
    warn("no se ha podido apuntar el evento", e);
  }
}

/** Vacía la cola y devuelve lo que había. */
function takeQueue(): TelemetryEvent[] {
  if (flushTimer !== null) window.clearTimeout(flushTimer);
  flushTimer = null;
  const events = queue;
  queue = [];
  return events;
}

function flush(): void {
  const events = takeQueue();
  if (events.length > 0) void send(events, 0);
}

function serialize(events: TelemetryEvent[]): string {
  const batch: TelemetryBatch = { events };
  return JSON.stringify(batch);
}

/** Envía un lote. `retries` es cuántos reintentos lleva ya. Nunca lanza. */
async function send(events: TelemetryEvent[], retries: number): Promise<void> {
  try {
    const response = await fetch(ENDPOINT!, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: serialize(events),
      // La ruta es pública: ni token ni cookies.
      credentials: "omit",
      // Si la página se cierra con el envío a medias, el navegador lo termina.
      keepalive: true,
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (response.ok) return;

    // Un 422 es un evento mal formado: repetirlo dará otro 422.
    if (!isTemporary(response.status)) {
      warn(`la API ha rechazado un lote (${response.status})`, await response.text());
      return;
    }
  } catch {
    // Sin red, API caída o sin respuesta a tiempo: se reintenta.
  }
  retryLater(events, retries);
}

function isTemporary(status: number): boolean {
  return status >= 500 || status === 408 || status === 429;
}

function retryLater(events: TelemetryEvent[], retries: number): void {
  if (retries >= RETRY_DELAYS_MS.length) {
    warn(`lote descartado tras ${retries} reintentos`, events);
    return;
  }
  const batch: WaitingBatch = {
    events,
    timer: window.setTimeout(() => {
      waiting.delete(batch);
      void send(events, retries + 1);
    }, RETRY_DELAYS_MS[retries]),
  };
  waiting.add(batch);
}

/**
 * Al ocultarse la página (cambiar de pestaña, cerrarla o irse a otra web) sale
 * todo lo pendiente. Puede ser la última ocasión: después, el navegador no
 * garantiza que se ejecute nada más.
 */
function listenToPageHide(): void {
  if (listening) return;
  listening = true;
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") sendPendingWithBeacon();
  });
}

function sendPendingWithBeacon(): void {
  const batches = [takeQueue()];
  for (const batch of waiting) {
    window.clearTimeout(batch.timer);
    batches.push(batch.events);
  }
  waiting.clear();

  for (const events of batches) {
    if (events.length === 0) continue;
    // sendBeacon no admite cabeceras: el tipo del Blob es lo que le dice a la
    // API que el cuerpo es JSON.
    const body = new Blob([serialize(events)], { type: "application/json" });
    // Devuelve false si el navegador no lo acepta. Si la página sigue viva,
    // el lote tendrá otra oportunidad.
    if (!navigator.sendBeacon(ENDPOINT!, body)) retryLater(events, 0);
  }
}

/** Solo en desarrollo: a quien usa la herramienta no le sirve de nada. */
function warn(message: string, detail: unknown): void {
  if (process.env.NODE_ENV === "development") {
    console.error(`[telemetría] ${message}`, detail);
  }
}
