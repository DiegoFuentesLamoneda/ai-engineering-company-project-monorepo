/**
 * El sobre de los eventos de telemetría.
 *
 * Es el mismo contrato que TelemetryEvent en
 * services/api/app/domains/telemetry/schemas.py y que
 * docs/telemetry/event-schemas.json. Si cambia uno, cambian los tres.
 */

/** La versión del esquema que cumplen los eventos. La API solo admite esta. */
export const TELEMETRY_SCHEMA_VERSION = "1.0.0";

export interface TelemetryEvent {
  /** UUID del evento. Un reintento lo repite: así se descartan duplicados. */
  eventId: string;
  /** Cuándo ocurrió, no cuándo se envió. ISO 8601 en UTC. */
  timestamp: string;
  /** Nulo antes del login. */
  sessionId: string | null;
  /** UUID de la cuenta, nunca el email ni el nombre. Nulo sin sesión. */
  userId: string | null;
  event_type: string;
  schemaVersion: string;
  /** Petición HTTP que causó el evento. Nulo si no lo causó ninguna. */
  requestId: string | null;
  /** Solo las propiedades que el plan permite a ese evento. */
  properties: Record<string, unknown>;
}

/** El cuerpo de POST /telemetry/events. */
export interface TelemetryBatch {
  events: TelemetryEvent[];
}
