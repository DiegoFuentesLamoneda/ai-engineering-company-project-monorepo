"use client";

import { useSearchParams } from "next/navigation";
import { valorPermitido } from "@/lib/filters";
import { CATEGORY_VALUES, COUNTRY_VALUES } from "@/lib/labels";
import type { SupplierFilters } from "@/types/supplier";

/**
 * Lee los filtros del directorio desde la URL.
 * Nunca se confia en el valor crudo: la URL la puede editar cualquiera, y la
 * API responderia 422 a un pais o una categoria fuera del BRIEFING.
 */
export function useSupplierFilters(): SupplierFilters {
  const searchParams = useSearchParams();

  return {
    country: valorPermitido(searchParams.get("country"), COUNTRY_VALUES),
    category: valorPermitido(searchParams.get("category"), CATEGORY_VALUES),
  };
}
