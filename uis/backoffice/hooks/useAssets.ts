"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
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
 * Los activos con su stock: cargando, error y datos, como useSuppliers. Lo
 * usan la página de activos y los desplegables de los dos formularios.
 */
export function useAssets(): EstadoActivos {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // Cada recarga suma uno y vuelve a lanzar el efecto.
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    let cancelado = false;

    async function cargar() {
      setIsLoading(true);
      setError(null);

      try {
        const respuesta = await getAssets();
        if (cancelado) return;
        setAssets(respuesta);
      } catch (e) {
        if (cancelado) return;
        setError(e instanceof ApiError ? e.message : "Error inesperado.");
        setAssets([]);
      } finally {
        if (!cancelado) setIsLoading(false);
      }
    }

    cargar();

    return () => {
      // Si el componente se desmonta antes de la respuesta, se descarta.
      cancelado = true;
    };
  }, [intento]);

  const recargar = useCallback(() => setIntento((n) => n + 1), []);

  return { assets, isLoading, error, recargar };
}
