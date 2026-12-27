"use client";

import { useSearchParams } from "next/navigation";
import FailedRunNotice from "@/components/FailedRunNotice";
import KpiByOfficeTable from "@/components/KpiByOfficeTable";
import LoadError from "@/components/LoadError";
import WeekSelector from "@/components/WeekSelector";
import { useWeeklyPerformance } from "@/hooks/useWeeklyPerformance";
import { formatearFechaCorta, formatearMoneda, formatearNumero } from "@/lib/format";
import { lunesDe, sumarDias } from "@/lib/weeks";
import type { WeeklyPerformance } from "@/types/reporting";

const contar = (valor: number) => formatearNumero(valor);

/** El reporte de una semana: el período y un bloque por KPI del BRIEFING. */
export default function WeeklyPerformanceView() {
  // La URL la edita cualquiera: una fecha que no sea lunes se lleva a su lunes.
  const weekStart = lunesDe(useSearchParams().get("week_start"));
  const { report, sinCalcular, isLoading, error, recargar } = useWeeklyPerformance(weekStart);

  return (
    <div className="space-y-8">
      <FailedRunNotice />
      <WeekSelector weekStart={weekStart} />

      {error ? (
        <LoadError titulo="No se ha podido cargar el reporte" detalle={error} onRetry={recargar} />
      ) : isLoading ? (
        <p role="status" className="py-12 text-center text-sm text-slate-400">
          Cargando el reporte…
        </p>
      ) : sinCalcular ? (
        <Aviso>
          {weekStart
            ? `La semana del ${formatearFechaCorta(weekStart)} no se ha calculado. Elige otra en la lista.`
            : "Todavía no se ha calculado ninguna semana."}
        </Aviso>
      ) : (
        report && <Reporte report={report} />
      )}
    </div>
  );
}

function Aviso({ children }: { children: string }) {
  return (
    <p
      role="status"
      className="rounded-lg border border-marca-800 bg-marca-900 px-4 py-8 text-center text-sm text-slate-300"
    >
      {children}
    </p>
  );
}

function Reporte({ report: { week_start, entries } }: { report: WeeklyPerformance }) {
  const domingo = sumarDias(week_start, 6);

  return (
    <>
      <p className="text-lg text-slate-200">
        Semana del{" "}
        <time dateTime={week_start} className="font-semibold text-white">
          {formatearFechaCorta(week_start)}
        </time>{" "}
        al{" "}
        <time dateTime={domingo} className="font-semibold text-white">
          {formatearFechaCorta(domingo)}
        </time>
      </p>

      {entries.length === 0 ? (
        <Aviso>Esta semana no hubo movimientos de material en ninguna oficina.</Aviso>
      ) : (
        <div className="space-y-10">
          <KpiByOfficeTable
            id="costo-de-material"
            title="Costo de material por oficina/programa"
            description="Cuánto gastó cada oficina en material para cada programa. Valencia va en euros y Miami en dólares: no se suman, y cada barra se compara solo con las de su oficina."
            entries={entries}
            value={(entry) => entry.total_material_cost}
            format={formatearMoneda}
            scalePerOffice
          />
          <KpiByOfficeTable
            id="kits-entregados"
            title="Kits entregados"
            description="Cuántas entregas de kits o certificados se hicieron a clientes, candidatos, consultores o agentes."
            entries={entries}
            value={(entry) => entry.kits_delivered_count}
            format={contar}
          />
          <KpiByOfficeTable
            id="frecuencia-de-escasez"
            title="Frecuencia de escasez"
            description="Cuántas veces el material de un programa cayó por debajo del mínimo. Si se repite, toca reimprimir o reordenar."
            entries={entries}
            value={(entry) => entry.shortage_events_count}
            format={contar}
          />
          <KpiByOfficeTable
            id="frecuencia-de-variacion-de-costo"
            title="Frecuencia de variación de costo"
            description="Cuántas veces un proveedor subió su costo de forma anómala respecto a su histórico. Si se repite, toca renegociar o buscar otro."
            entries={entries}
            value={(entry) => entry.cost_variance_events_count}
            format={contar}
          />
          <p className="text-sm text-slate-400">
            «—» significa que ese programa no tuvo actividad en esa oficina. Las semanas van de
            lunes a domingo, en horario UTC.
          </p>
        </div>
      )}
    </>
  );
}
