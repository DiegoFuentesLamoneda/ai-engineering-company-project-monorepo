"use client";

import { useSearchParams } from "next/navigation";
import { valorPermitido } from "@/lib/filters";
import {
  BRANCH_VALUES,
  MANAGER_CATEGORY_VALUES,
  MANAGER_STATUS_VALUES,
  ORIGIN_VALUES,
} from "@/lib/labels";
import type { IncidentFilters } from "@/types/incident-manager";

/**
 * Lee los filtros del gestor desde la URL. Nunca se confía en el valor crudo:
 * la URL la puede editar cualquiera, y la API respondería 400 a un estado o
 * una sede fuera del briefing.
 */
export function useIncidentFilters(): IncidentFilters {
  const searchParams = useSearchParams();

  return {
    status: valorPermitido(searchParams.get("status"), MANAGER_STATUS_VALUES),
    origin: valorPermitido(searchParams.get("origin"), ORIGIN_VALUES),
    branch: valorPermitido(searchParams.get("branch"), BRANCH_VALUES),
    category: valorPermitido(searchParams.get("category"), MANAGER_CATEGORY_VALUES),
  };
}
