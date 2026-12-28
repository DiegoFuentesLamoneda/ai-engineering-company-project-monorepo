import { programmeLabel, REPORT_OFFICE_LABELS, REPORT_OFFICE_VALUES } from "@/lib/labels";
import type { PerformanceEntry, ReportOffice } from "@/types/reporting";

interface Props {
  id: string;
  title: string;
  /** Qué mide el KPI, en palabras de la persona que lo lee. */
  description: string;
  entries: PerformanceEntry[];
  value: (entry: PerformanceEntry) => number;
  format: (value: number, currency: string) => string;
  /**
   * Si las oficinas no comparten unidad (EUR y USD), la barra más larga de cada
   * una es la suya: una escala común compararía euros con dólares.
   */
  scalePerOffice?: boolean;
}

/** Un KPI del reporte: el total de cada oficina y, debajo, cada programa. */
export default function KpiByOfficeTable({
  id,
  title,
  description,
  entries,
  value,
  format,
  scalePerOffice = false,
}: Props) {
  const programas = [...new Set(entries.map((entry) => entry.programme_id))].sort((a, b) =>
    programmeLabel(a).localeCompare(programmeLabel(b), "es"),
  );
  const deOficina = (office: ReportOffice) => entries.filter((entry) => entry.office === office);

  function maximo(office: ReportOffice): number {
    return Math.max(0, ...(scalePerOffice ? deOficina(office) : entries).map(value));
  }

  function total(office: ReportOffice): string {
    const filas = deOficina(office);
    if (filas.length === 0) return "—";
    return format(
      filas.reduce((suma, fila) => suma + value(fila), 0),
      filas[0].currency,
    );
  }

  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="text-lg font-semibold text-white">
        {title}
      </h2>
      <p className="mb-3 mt-1 text-sm text-slate-400">{description}</p>

      <div className="overflow-x-auto rounded-lg border border-marca-800 bg-marca-900 shadow-sm">
        <table aria-labelledby={id} className="w-full table-fixed border-collapse text-sm">
          <thead className="text-left text-slate-200">
            <tr className="bg-marca-800">
              <th scope="col" className="px-2 sm:px-4 py-3 font-medium">
                Programa
              </th>
              {REPORT_OFFICE_VALUES.map((office) => (
                <th key={office} scope="col" className="px-2 sm:px-4 py-3 font-medium">
                  {REPORT_OFFICE_LABELS[office]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className="text-white">
              <th scope="row" className="px-2 sm:px-4 py-3 text-left font-semibold">
                Total de la oficina
              </th>
              {REPORT_OFFICE_VALUES.map((office) => (
                <td key={office} className="px-2 sm:px-4 py-3 font-semibold sm:text-xl">
                  {total(office)}
                </td>
              ))}
            </tr>
            {programas.map((programa) => (
              <tr key={programa} className="border-t border-marca-800 text-slate-200">
                <th scope="row" className="break-words px-2 sm:px-4 py-2.5 text-left font-normal">
                  {programmeLabel(programa)}
                </th>
                {REPORT_OFFICE_VALUES.map((office) => {
                  const fila = deOficina(office).find((entry) => entry.programme_id === programa);
                  return (
                    <td key={office} className="px-2 sm:px-4 py-2.5">
                      {fila ? (
                        <>
                          <span className="tabular-nums">{format(value(fila), fila.currency)}</span>
                          <Barra valor={value(fila)} maximo={maximo(office)} />
                        </>
                      ) : (
                        <>
                          <span aria-hidden="true">—</span>
                          <span className="sr-only">Sin actividad</span>
                        </>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** Solo para comparar de un vistazo: la cifra está escrita encima. */
function Barra({ valor, maximo }: { valor: number; maximo: number }) {
  if (valor <= 0) return null;
  return (
    <span aria-hidden="true" className="mt-1.5 block h-2 max-w-xs">
      <span
        className="block h-full rounded-r bg-acento-500"
        style={{ width: `${(valor / maximo) * 100}%` }}
      />
    </span>
  );
}
