/**
 * El informe técnico de GET /telemetry/report.
 *
 * Es el contrato de services/api/app/domains/telemetry/report.py. Cada métrica
 * se llama igual que la función de services/telemetry/analysis.py que la
 * calcula, y es una lista de filas ya agrupadas.
 */

/** Los tipos de evento de docs/telemetry/event-schemas.json. */
export type TelemetryEventType =
  | "inbound_order_created"
  | "outbound_order_created"
  | "stock_threshold_triggered"
  | "direct_stock_edit_rejected"
  | "kit_cost_variance_detected"
  | "order_validation_failed"
  | "order_rejected"
  | "product_created"
  | "supplier_rate_updated"
  | "incident_file_analyzed"
  | "incident_file_rejected"
  | "incident_status_changed"
  | "login_succeeded"
  | "login_failed"
  | "session_expired"
  | "access_denied"
  | "password_reset_requested"
  | "api_latency_recorded"
  | "page_load_recorded"
  | "cache_lookup_recorded"
  | "web_vital_recorded"
  | "frontend_error_captured"
  | "api_error_recorded"
  | "api_request_failed"
  | "page_viewed"
  | "form_started"
  | "form_abandoned"
  | "list_filtered";

/** El día de cada fila es UTC, en formato "2026-12-24". */
export interface EventsPerDayRow {
  date: string;
  event_type: TelemetryEventType;
  events: number;
}

export interface ErrorRateRow {
  date: string;
  event_type: TelemetryEventType;
  errors: number;
  /** Todos los eventos de ese día, sean o no errores. */
  total_events: number;
  /** De 0 a 1. */
  error_rate: number;
}

export interface PageLoadRow {
  date: string;
  /** La pantalla sin identificadores: "/candidates/[id]". */
  route: string;
  loads: number;
  lcp_ms_avg: number;
  /** Nulo si el navegador no midió el TTFB en ninguna carga. */
  ttfb_ms_avg: number | null;
  lcp_ms_p95: number;
}

export interface AuthFailureRow {
  date: string;
  failed: number;
  /** Intentos: los fallidos más los correctos. */
  attempts: number;
  /** De 0 a 1. */
  failure_rate: number;
}

export interface TelemetryReport {
  /** Fechas ISO 8601 en UTC. `to` no entra en el período. */
  period: { from: string; to: string };
  metrics: {
    events_per_day: EventsPerDayRow[];
    error_rate_by_type: ErrorRateRow[];
    page_load_by_route: PageLoadRow[];
    auth_failure_rate: AuthFailureRow[];
  };
}
