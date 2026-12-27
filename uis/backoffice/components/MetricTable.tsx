import type { ReactNode } from "react";

export interface MetricColumn<Row> {
  header: string;
  /** Las cifras van a la derecha, para comparar una fila con otra. */
  numeric?: boolean;
  cell: (row: Row) => ReactNode;
}

interface Props<Row> {
  id: string;
  title: string;
  /** La pregunta técnica que responde la métrica. */
  question: string;
  /** Lo que dice la tabla cuando el período no tiene filas. */
  empty: string;
  columns: MetricColumn<Row>[];
  rows: Row[];
  rowKey: (row: Row) => string;
}

/** Una métrica del informe técnico: su pregunta y sus filas, tal como llegan de la API. */
export default function MetricTable<Row>({
  id,
  title,
  question,
  empty,
  columns,
  rows,
  rowKey,
}: Props<Row>) {
  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="text-lg font-semibold text-white">
        {title}
      </h2>
      <p className="mb-3 mt-1 text-sm text-slate-400">{question}</p>

      {rows.length === 0 ? (
        <p className="rounded-lg border border-marca-800 bg-marca-900 py-8 text-center text-sm text-slate-400">
          {empty}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-marca-800 bg-marca-900 shadow-sm">
          <table aria-labelledby={id} className="w-full border-collapse text-sm">
            <thead className="text-left text-slate-200">
              <tr>
                {columns.map((column) => (
                  <th
                    key={column.header}
                    scope="col"
                    className={`whitespace-nowrap bg-marca-800 px-4 py-3 font-medium ${
                      column.numeric ? "text-right" : ""
                    }`}
                  >
                    {column.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={rowKey(row)} className="border-t border-marca-800 text-slate-200">
                  {columns.map((column) => (
                    <td
                      key={column.header}
                      className={`whitespace-nowrap px-4 py-2.5 ${
                        column.numeric ? "text-right tabular-nums" : ""
                      }`}
                    >
                      {column.cell(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
