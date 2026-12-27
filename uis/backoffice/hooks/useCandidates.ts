"use client";

import { useApiData } from "@/hooks/useApiData";
import { getCandidates, type CandidateFilters } from "@/lib/api";
import type { Candidate } from "@/types/candidate";

interface EstadoCandidaturas {
  candidates: Candidate[];
  total: number;
  isLoading: boolean;
  error: string | null;
  /** Vuelve a pedir la lista: el botón «Reintentar». */
  recargar: () => void;
}

/** Las candidaturas que coinciden con los filtros, y cuántas son en total. */
export function useCandidates(filters: CandidateFilters): EstadoCandidaturas {
  const { data, isLoading, error, recargar } = useApiData(getCandidates, filters);
  // La API mock es de terceros: si un dia falta el sobre, lista vacia.
  return { candidates: data?.data ?? [], total: data?.total ?? 0, isLoading, error, recargar };
}
