"use client";

import { useApiData } from "@/hooks/useApiData";
import { getNotes } from "@/lib/api";

/**
 * Carga las notas de una candidatura.
 * Expone setNotes para que anadir o borrar actualice la lista en memoria
 * sin tener que volver a pedirla entera.
 */
export function useNotes(recordId: string) {
  const { data, setData, isLoading, error, recargar } = useApiData(getNotes, recordId);
  return { notes: data ?? [], setNotes: setData, isLoading, error, recargar };
}
