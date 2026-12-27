"use client";

import { usePathname, useRouter } from "next/navigation";
import { formatearFechaCorta } from "@/lib/format";
import { sumarDias, ultimasSemanas } from "@/lib/weeks";

const SEMANAS_EN_LA_LISTA = 12;

interface Props {
  /** El lunes elegido en la URL, o undefined para la semana más reciente. */
  weekStart: string | undefined;
}

/** La semana del reporte. Vive en la URL: un enlace abre siempre la misma semana. */
export default function WeekSelector({ weekStart }: Props) {
  const router = useRouter();
  const pathname = usePathname();

  const semanas = ultimasSemanas(SEMANAS_EN_LA_LISTA);
  // Un enlace antiguo puede pedir una semana que ya no está en la lista.
  if (weekStart && !semanas.includes(weekStart)) semanas.push(weekStart);

  return (
    <div>
      <label
        htmlFor="semana"
        className="mb-1 block text-xs uppercase tracking-wide text-slate-400"
      >
        Semana
      </label>
      <select
        id="semana"
        value={weekStart ?? ""}
        onChange={(evento) => {
          const lunes = evento.target.value;
          router.replace(lunes ? `${pathname}?week_start=${lunes}` : pathname, { scroll: false });
        }}
        className="rounded-md border border-marca-700 bg-marca-900 px-3 py-2 text-sm text-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
      >
        <option value="">La más reciente</option>
        {semanas.map((lunes) => (
          <option key={lunes} value={lunes}>
            {formatearFechaCorta(lunes)} – {formatearFechaCorta(sumarDias(lunes, 6))}
          </option>
        ))}
      </select>
    </div>
  );
}
