"use client";

import { useApiData } from "@/hooks/useApiData";
import { getCandidate } from "@/lib/api";

/**
 * Carga una candidatura por id.
 * Devuelve tambien setCandidate para que quien mute (PATCH, PUT) pueda
 * refrescar la vista con la respuesta del servidor, sin volver a pedirla.
 */
export function useCandidate(id: string) {
  const { data, setData, isLoading, error } = useApiData(getCandidate, id);
  return { candidate: data, setCandidate: setData, isLoading, error };
}
