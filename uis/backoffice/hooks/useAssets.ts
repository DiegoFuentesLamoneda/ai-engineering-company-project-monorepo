"use client";

import { useApiData } from "@/hooks/useApiData";
import { getAssets } from "@/lib/inventory";
import type { Asset } from "@/types/inventory";

interface EstadoActivos {
  assets: Asset[];
  isLoading: boolean;
  error: string | null;
  /** Vuelve a pedir la lista: el botón «Reintentar», o tras registrar una orden. */
  recargar: () => void;
}

/**
 * Los activos con su stock: cargando, error y datos. Lo
 * usan la página de activos y los desplegables de los dos formularios.
 */
export function useAssets(): EstadoActivos {
  const { data, isLoading, error, recargar } = useApiData(getAssets, null);
  return { assets: data ?? [], isLoading, error, recargar };
}
