"use client";

import { useCallback } from "react";
import { useApiData } from "@/hooks/useApiData";
import { getSuppliers } from "@/lib/api";
import type { SupplierListItem, SupplierFilters } from "@/types/supplier";

interface EstadoProveedores {
  suppliers: SupplierListItem[];
  isLoading: boolean;
  error: string | null;
  /** Vuelve a pedir la lista: el botón «Reintentar». */
  recargar: () => void;
  /** Sustituye una fila por la version que acaba de devolver la API. */
  reemplazar: (actualizado: SupplierListItem) => void;
}

/** Los proveedores que coinciden con los filtros, y el refresco de una fila. */
export function useSuppliers(filters: SupplierFilters): EstadoProveedores {
  const { data, setData, isLoading, error, recargar } = useApiData(getSuppliers, filters);

  // Los PATCH devuelven el proveedor completo: con eso basta para refrescar la
  // fila, sin pedir otra vez la lista. Ni la tarifa ni el estado cambian el
  // pais o las categorias, asi que la fila sigue cumpliendo el filtro.
  const reemplazar = useCallback(
    (actualizado: SupplierListItem) => {
      setData((filas) => filas?.map((s) => (s.id === actualizado.id ? actualizado : s)) ?? null);
    },
    [setData],
  );

  return { suppliers: data ?? [], isLoading, error, recargar, reemplazar };
}
