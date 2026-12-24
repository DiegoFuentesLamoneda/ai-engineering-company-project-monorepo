"use client";

import { useSearchParams } from "next/navigation";
import { valorPermitido } from "@/lib/filters";
import { STAGE_VALUES, STATUS_VALUES } from "@/lib/labels";
import type { Stage, Status } from "@/types/candidate";

export interface FiltrosActivos {
  status?: Status;
  stage?: Stage;
  search?: string;
}

/**
 * Lee los filtros desde la URL.
 * Nunca se confia en el valor crudo: la URL la puede editar cualquiera.
 */
export function useCandidateFilters(): FiltrosActivos {
  const searchParams = useSearchParams();

  const search = searchParams.get("search") ?? "";

  return {
    status: valorPermitido(searchParams.get("status"), STATUS_VALUES),
    stage: valorPermitido(searchParams.get("stage"), STAGE_VALUES),
    search: search.trim() || undefined,
  };
}
