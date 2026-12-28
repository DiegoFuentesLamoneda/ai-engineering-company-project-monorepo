"use client";

import { Suspense, useCallback, useState } from "react";
import IncidentManagerFilters, { IncidentFiltersFallback } from "@/components/IncidentManagerFilters";
import IncidentManagerList, { IncidentListLoading } from "@/components/IncidentManagerList";
import IncidentSummaryPanel from "@/components/IncidentSummaryPanel";

/**
 * Resumen, filtros y lista del gestor. Lo único que comparten es `revision`:
 * cuando la lista confirma un cambio de estado, el resumen se vuelve a pedir.
 * Cada parte carga sus datos por su cuenta, así que un fallo en una no tumba
 * a las demás.
 *
 * Los filtros y la lista leen la URL con useSearchParams, y eso exige una
 * frontera de Suspense para prerenderizar. Va solo alrededor de ellos: así el
 * resumen ya sale en el HTML, y mientras tanto los filtros guardan su sitio.
 */
export default function IncidentManager() {
  const [revision, setRevision] = useState(0);
  const alCambiarEstado = useCallback(() => setRevision((n) => n + 1), []);

  return (
    <>
      <IncidentSummaryPanel revision={revision} />
      <Suspense
        fallback={
          <>
            <IncidentFiltersFallback />
            <IncidentListLoading />
          </>
        }
      >
        <IncidentManagerFilters />
        <IncidentManagerList onEstadoCambiado={alCambiarEstado} />
      </Suspense>
    </>
  );
}
