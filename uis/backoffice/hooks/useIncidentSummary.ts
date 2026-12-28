"use client";

import { useApiData } from "@/hooks/useApiData";
import { getIncidentSummary } from "@/lib/api";
import type { IncidentSummary } from "@/types/incident-manager";

interface EstadoResumen {
  summary: IncidentSummary | null;
  isLoading: boolean;
  error: string | null;
  recargar: () => void;
}

/**
 * El resumen del gestor. Va aparte de la lista a propósito: si /summary falla,
 * falla solo el panel y la lista sigue funcionando.
 *
 * `revision` lo sube la página cada vez que se confirma un cambio de estado:
 * el resumen se vuelve a pedir y los totales no se quedan atrasados.
 */
export function useIncidentSummary(revision: number): EstadoResumen {
  // La API no recibe `revision`: solo está para que, al subir, se vuelva a pedir.
  const { data, isLoading, error, recargar } = useApiData(getIncidentSummary, revision);
  return { summary: data, isLoading, error, recargar };
}
