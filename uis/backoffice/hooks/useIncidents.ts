"use client";

import { useCallback } from "react";
import { useApiData } from "@/hooks/useApiData";
import { getIncidents, updateIncidentStatus } from "@/lib/api";
import type {
  Incident,
  IncidentFilters,
  IncidentManagerStatus,
} from "@/types/incident-manager";

interface EstadoIncidencias {
  incidents: Incident[];
  isLoading: boolean;
  error: string | null;
  /** Vuelve a pedir la lista: el botón «Reintentar». */
  recargar: () => void;
  /**
   * Cambia el estado de una fila al momento y lo confirma con la API. Si la
   * API lo rechaza, la fila vuelve a como estaba y el error se relanza.
   */
  cambiarEstado: (incident: Incident, destino: IncidentManagerStatus) => Promise<void>;
}

/** Las incidencias que cumplen los filtros, y el cambio de estado de una de ellas. */
export function useIncidents(filters: IncidentFilters): EstadoIncidencias {
  const { data, setData, isLoading, error, recargar } = useApiData(getIncidents, filters);

  const cambiarEstado = useCallback(
    async (incident: Incident, destino: IncidentManagerStatus) => {
      const sustituir = (nueva: Incident) =>
        setData((filas) => filas?.map((i) => (i.id === nueva.id ? nueva : i)) ?? null);

      // Optimista: la fila cambia ya, sin esperar a la red.
      sustituir({ ...incident, status: destino });
      try {
        // La respuesta trae el updated_at nuevo: es la versión buena.
        sustituir(await updateIncidentStatus(incident.id, destino));
      } catch (e) {
        // Rechazado: la fila vuelve exactamente a como estaba.
        sustituir(incident);
        throw e;
      }
    },
    [setData],
  );

  return { incidents: data ?? [], isLoading, error, recargar, cambiarEstado };
}
