/**
 * El reporte semanal de GET /reporting/weekly-office-program-performance.
 * Es el contrato de services/reporting/schemas.py.
 */

export type ReportOffice = "valencia" | "miami";

/** Una fila por oficina y programa. Sin fila, ese programa no tuvo actividad en esa oficina. */
export interface PerformanceEntry {
  office: ReportOffice;
  /** Identificador libre, como "ventas-b2b": pueden aparecer programas nuevos. */
  programme_id: string;
  total_material_cost: number;
  kits_delivered_count: number;
  shortage_events_count: number;
  cost_variance_events_count: number;
  /** La moneda de la oficina: EUR en Valencia, USD en Miami. Nunca se suman entre sí. */
  currency: string;
}

export interface WeeklyPerformance {
  /** El lunes de la semana: "2026-12-14". */
  week_start: string;
  /** Vacía si la semana está calculada y no hubo actividad. */
  entries: PerformanceEntry[];
}

export type PipelineRunStatus = "running" | "completed" | "failed";

/**
 * La última corrida del pipeline, de GET /reporting/pipeline-runs/latest. Solo
 * los campos que usa la página: los demás son diagnóstico para el equipo técnico.
 */
export interface PipelineRun {
  status: PipelineRunStatus;
  /** El lunes de la semana pedida a mano; null si la corrida eligió las semanas. */
  requested_week_start: string | null;
  started_at: string;
}
