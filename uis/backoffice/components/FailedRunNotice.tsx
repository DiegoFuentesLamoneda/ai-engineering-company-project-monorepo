"use client";

import { useLatestPipelineRun } from "@/hooks/useLatestPipelineRun";
import { formatearFechaCorta, formatearFechaHora } from "@/lib/format";

/**
 * Avisa de que el último cálculo del reporte falló. Sin él, la página enseñaría
 * la última semana guardada como si estuviera al día. No pinta nada en el resto
 * de los casos.
 */
export default function FailedRunNotice() {
  const run = useLatestPipelineRun();
  if (run?.status !== "failed") return null;

  const semana = run.requested_week_start;

  return (
    <div
      role="status"
      className="rounded-lg border border-amber-800 bg-amber-950/60 px-4 py-3 text-sm text-amber-100"
    >
      <p className="font-medium">
        {semana
          ? `No se pudo calcular la semana del ${formatearFechaCorta(semana)}`
          : "La última actualización del reporte falló"}
      </p>
      <p className="mt-1">
        Se intentó el{" "}
        <time dateTime={run.started_at}>{formatearFechaHora(run.started_at)}</time>. Puede faltar una
        semana o haber cifras sin poner al día: aquí solo aparece lo último que se guardó bien.
        Avisa al equipo técnico.
      </p>
    </div>
  );
}
