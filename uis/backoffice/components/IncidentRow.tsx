import { memo } from "react";
import IncidentStatusControl from "@/components/IncidentStatusControl";
import { formatearFechaHora } from "@/lib/format";
import {
  BRANCH_LABELS,
  MANAGER_CATEGORY_LABELS,
  ORIGIN_LABELS,
  SLA_BREACH_CATEGORY,
} from "@/lib/labels";
import type { IncidentListItem, IncidentManagerStatus } from "@/types/incident-manager";

interface Props {
  incident: IncidentListItem;
  /** Tiene que ser estable (useCallback): si cambia, se repintan todas las filas. */
  onCambiar: (incident: IncidentListItem, destino: IncidentManagerStatus) => Promise<void>;
}

/**
 * Una fila del gestor. Con memo, al cambiar el estado de una incidencia solo
 * se repinta la suya: las demás siguen siendo el mismo objeto.
 */
function IncidentRow({ incident, onCambiar }: Props) {
  const critica = incident.category === SLA_BREACH_CATEGORY;
  return (
    <tr className="border-t border-marca-800 align-top text-slate-200 hover:bg-marca-800">
      <td className="max-w-md px-4 py-3">
        <span className="font-medium text-white">{incident.title}</span>
        <span className="mt-0.5 line-clamp-2 block text-xs text-slate-400">
          {incident.description}
        </span>
      </td>
      <td className="px-4 py-3">
        <span
          className={
            critica
              ? "inline-block rounded border border-red-500 bg-red-950 px-1.5 py-0.5 text-xs font-medium text-red-100"
              : undefined
          }
        >
          {MANAGER_CATEGORY_LABELS[incident.category]}
        </span>
      </td>
      <td className="px-4 py-3">{ORIGIN_LABELS[incident.origin]}</td>
      <td className="px-4 py-3">{BRANCH_LABELS[incident.branch]}</td>
      <td className="whitespace-nowrap px-4 py-3 text-slate-400">
        {formatearFechaHora(incident.created_at)}
      </td>
      <td className="px-4 py-3">
        <IncidentStatusControl incident={incident} onCambiar={onCambiar} />
      </td>
    </tr>
  );
}

export default memo(IncidentRow);
