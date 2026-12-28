/**
 * Qué petición HTTP está causando lo que ocurre ahora.
 *
 * track() no recibe el requestId: el servicio de telemetría lo lee de aquí.
 * Quien hace la petición (lib/api.ts) envuelve lo que ocurre a causa de ella:
 *
 *     withRequestId(id, () => track("api_request_failed", { ... }));
 *
 * La función tiene que ser síncrona. El valor solo dura lo que dura la
 * llamada, y por eso dos peticiones a la vez no se mezclan: con un "último
 * id" global, la respuesta de una se apuntaría a la otra.
 */

let actual: string | null = null;

export function currentRequestId(): string | null {
  return actual;
}

export function withRequestId(requestId: string, accion: () => void): void {
  const anterior = actual;
  actual = requestId;
  try {
    accion();
  } finally {
    actual = anterior;
  }
}
