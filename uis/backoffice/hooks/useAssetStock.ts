"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { getAsset } from "@/lib/inventory";
import type { Asset } from "@/types/inventory";

interface EstadoStock {
  /** El activo con el stock de este momento; null sin activo elegido o mientras carga. */
  asset: Asset | null;
  isLoading: boolean;
  error: string | null;
  /** Vuelve a pedir el stock: tras registrar una salida o tras un 400. */
  recargar: () => void;
}

/**
 * El stock actual del activo elegido, pedido a la API cada vez que cambia la
 * selección (GET /inventory/products/{id}). No se reutiliza el de la lista
 * de activos: puede tener minutos, y otra persona puede haber registrado una
 * salida mientras tanto.
 */
export function useAssetStock(assetId: number | null): EstadoStock {
  const [asset, setAsset] = useState<Asset | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    // Sin activo elegido no hay nada que pedir (lo anterior se oculta abajo).
    if (assetId === null) return;

    let cancelado = false;

    async function cargar(id: number) {
      // El stock anterior no se borra: al refrescar el mismo activo se sigue
      // viendo hasta que llega el nuevo, sin parpadeo. El de otro activo no
      // se ve nunca: lo filtra el return de abajo.
      setIsLoading(true);
      setError(null);

      try {
        const respuesta = await getAsset(id);
        if (cancelado) return;
        setAsset(respuesta);
      } catch (e) {
        if (cancelado) return;
        setError(e instanceof ApiError ? e.message : "Error inesperado.");
      } finally {
        if (!cancelado) setIsLoading(false);
      }
    }

    cargar(assetId);

    return () => {
      // Si se cambia de activo antes de que llegue la respuesta, la vieja se
      // descarta: así nunca se ve el stock de otro activo.
      cancelado = true;
    };
  }, [assetId, intento]);

  const recargar = useCallback(() => setIntento((n) => n + 1), []);

  // Sin selección, nada; y nunca el activo de una selección anterior.
  if (assetId === null) {
    return { asset: null, isLoading: false, error: null, recargar };
  }
  return { asset: asset?.id === assetId ? asset : null, isLoading, error, recargar };
}
