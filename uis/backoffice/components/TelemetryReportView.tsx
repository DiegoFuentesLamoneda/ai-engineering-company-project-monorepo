"use client";

import LoadError from "@/components/LoadError";
import MetricTable, { type MetricColumn } from "@/components/MetricTable";
import { useTelemetryReport } from "@/hooks/useTelemetryReport";
import {
  formatearFechaCorta,
  formatearFechaHoraUtc,
  formatearNumero,
  formatearPorcentaje,
} from "@/lib/format";
import { SCREEN_LABELS, TELEMETRY_EVENT_LABELS } from "@/lib/labels";
import type {
  AuthFailureRow,
  ErrorRateRow,
  EventsPerDayRow,
  PageLoadRow,
} from "@/types/telemetry-report";

/** Una barra para comparar filas de un vistazo. La cifra está en otra columna. */
function Barra({ fraccion, esError = false }: { fraccion: number; esError?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className="block h-2 w-40 overflow-hidden rounded-full bg-marca-950"
    >
      <span
        className={`block h-full rounded-full ${esError ? "bg-red-500" : "bg-acento-500"}`}
        style={{ width: `${Math.min(1, fraccion) * 100}%` }}
      />
    </span>
  );
}

function milisegundos(valor: number | null): string {
  return valor === null ? "—" : `${formatearNumero(valor)} ms`;
}

function etiquetaEvento(tipo: EventsPerDayRow["event_type"]): string {
  return TELEMETRY_EVENT_LABELS[tipo] ?? tipo;
}

function columnasEventos(maximo: number): MetricColumn<EventsPerDayRow>[] {
  return [
    { header: "Día", cell: (fila) => formatearFechaCorta(fila.date) },
    { header: "Evento", cell: (fila) => etiquetaEvento(fila.event_type) },
    { header: "Eventos", numeric: true, cell: (fila) => formatearNumero(fila.events) },
    { header: "Comparación", cell: (fila) => <Barra fraccion={fila.events / maximo} /> },
  ];
}

const COLUMNAS_ERRORES: MetricColumn<ErrorRateRow>[] = [
  { header: "Día", cell: (fila) => formatearFechaCorta(fila.date) },
  { header: "Error", cell: (fila) => etiquetaEvento(fila.event_type) },
  { header: "Errores", numeric: true, cell: (fila) => formatearNumero(fila.errors) },
  { header: "Eventos del día", numeric: true, cell: (fila) => formatearNumero(fila.total_events) },
  { header: "Tasa", numeric: true, cell: (fila) => formatearPorcentaje(fila.error_rate * 100) },
  { header: "De 0 a 100 %", cell: (fila) => <Barra fraccion={fila.error_rate} esError /> },
];

function columnasCarga(maximo: number): MetricColumn<PageLoadRow>[] {
  return [
    { header: "Día", cell: (fila) => formatearFechaCorta(fila.date) },
    { header: "Pantalla", cell: (fila) => SCREEN_LABELS[fila.route] ?? fila.route },
    { header: "Cargas", numeric: true, cell: (fila) => formatearNumero(fila.loads) },
    { header: "TTFB medio", numeric: true, cell: (fila) => milisegundos(fila.ttfb_ms_avg) },
    { header: "LCP medio", numeric: true, cell: (fila) => milisegundos(fila.lcp_ms_avg) },
    { header: "LCP p95", numeric: true, cell: (fila) => milisegundos(fila.lcp_ms_p95) },
    { header: "Comparación (p95)", cell: (fila) => <Barra fraccion={fila.lcp_ms_p95 / maximo} /> },
  ];
}

const COLUMNAS_LOGIN: MetricColumn<AuthFailureRow>[] = [
  { header: "Día", cell: (fila) => formatearFechaCorta(fila.date) },
  { header: "Fallidos", numeric: true, cell: (fila) => formatearNumero(fila.failed) },
  { header: "Intentos", numeric: true, cell: (fila) => formatearNumero(fila.attempts) },
  { header: "Tasa", numeric: true, cell: (fila) => formatearPorcentaje(fila.failure_rate * 100) },
  { header: "De 0 a 100 %", cell: (fila) => <Barra fraccion={fila.failure_rate} esError /> },
];

/** El informe técnico: el período y una tabla por métrica de GET /telemetry/report. */
export default function TelemetryReportView() {
  const { report, isLoading, error, recargar } = useTelemetryReport();

  if (error) {
    return (
      <LoadError titulo="No se ha podido cargar el informe" detalle={error} onRetry={recargar} />
    );
  }
  if (isLoading || !report) {
    return (
      <p role="status" className="py-12 text-center text-sm text-slate-400">
        Cargando el informe…
      </p>
    );
  }

  const { period, metrics } = report;
  // El 1 evita dividir entre cero.
  const maxEventos = Math.max(1, ...metrics.events_per_day.map((fila) => fila.events));
  const maxLcp = Math.max(1, ...metrics.page_load_by_route.map((fila) => fila.lcp_ms_p95));

  return (
    <div className="space-y-10">
      <p className="text-sm text-slate-300">
        Período: del{" "}
        <time dateTime={period.from} className="font-medium text-white">
          {formatearFechaHoraUtc(period.from)}
        </time>{" "}
        al{" "}
        <time dateTime={period.to} className="font-medium text-white">
          {formatearFechaHoraUtc(period.to)}
        </time>
        . Horas y días en UTC.
      </p>

      <MetricTable
        id="eventos-por-dia"
        title="Eventos por día"
        question="¿Está llegando la telemetría, y cuánto de cada tipo?"
        empty="No hay eventos en este período."
        columns={columnasEventos(maxEventos)}
        rows={metrics.events_per_day}
        rowKey={(fila) => `${fila.date}-${fila.event_type}`}
      />
      <MetricTable
        id="tasa-de-error"
        title="Tasa de error por tipo"
        question="¿Qué parte de los eventos de cada día son errores técnicos, y de qué tipo?"
        empty="No hay eventos en este período."
        columns={COLUMNAS_ERRORES}
        rows={metrics.error_rate_by_type}
        rowKey={(fila) => `${fila.date}-${fila.event_type}`}
      />
      <MetricTable
        id="carga-por-pantalla"
        title="Tiempo de carga por pantalla"
        question="¿Qué pantallas tardan más en cargar? TTFB: hasta el primer byte. LCP: hasta ver el contenido principal. p95: el 95 % de las cargas tarda eso o menos."
        empty="No hay cargas medidas en este período."
        columns={columnasCarga(maxLcp)}
        rows={metrics.page_load_by_route}
        rowKey={(fila) => `${fila.date}-${fila.route}`}
      />
      <MetricTable
        id="fallos-de-login"
        title="Fallos de inicio de sesión"
        question="¿Qué parte de los intentos de entrar falla cada día?"
        empty="No hay intentos de inicio de sesión en este período."
        columns={COLUMNAS_LOGIN}
        rows={metrics.auth_failure_rate}
        rowKey={(fila) => fila.date}
      />
    </div>
  );
}
