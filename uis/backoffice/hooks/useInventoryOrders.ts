"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { getInventoryOrders } from "@/lib/inventory";
import type { AssetEntry, AssetExit } from "@/types/inventory";

/**
 * Una fila del historial. La API devuelve entradas y salidas en dos listas
 * porque no tienen los mismos campos; aquí se juntan en una sola, cada una
 * marcada con su tipo, para leerlas en orden de fecha.
 */
export type InventoryOrderRow =
  | { kind: "entry"; order: AssetEntry }
  | { kind: "exit"; order: AssetExit };

interface EstadoHistorial {
  orders: InventoryOrderRow[];
  totalEntries: number;
  totalExits: number;
  isLoading: boolean;
  error: string | null;
  recargar: () => void;
}

/** La fecha de una orden en milisegundos; una fecha ilegible va al final. */
function instante(row: InventoryOrderRow): number {
  const ms = Date.parse(row.order.created_at);
  return Number.isNaN(ms) ? 0 : ms;
}

/** Todas las órdenes del inventario, de la más reciente a la más antigua. */
export function useInventoryOrders(): EstadoHistorial {
  const [orders, setOrders] = useState<InventoryOrderRow[]>([]);
  const [totales, setTotales] = useState({ entries: 0, exits: 0 });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    let cancelado = false;

    async function cargar() {
      setIsLoading(true);
      setError(null);

      try {
        const { entries, exits } = await getInventoryOrders();
        if (cancelado) return;

        const filas: InventoryOrderRow[] = [
          ...entries.map((order) => ({ kind: "entry" as const, order })),
          ...exits.map((order) => ({ kind: "exit" as const, order })),
        ];
        // A igual fecha, la de id mayor primero: es la que se guardó después.
        filas.sort((a, b) => instante(b) - instante(a) || b.order.id - a.order.id);

        setOrders(filas);
        setTotales({ entries: entries.length, exits: exits.length });
      } catch (e) {
        if (cancelado) return;
        setError(e instanceof ApiError ? e.message : "Error inesperado.");
        setOrders([]);
      } finally {
        if (!cancelado) setIsLoading(false);
      }
    }

    cargar();

    return () => {
      cancelado = true;
    };
  }, [intento]);

  const recargar = useCallback(() => setIntento((n) => n + 1), []);

  return {
    orders,
    totalEntries: totales.entries,
    totalExits: totales.exits,
    isLoading,
    error,
    recargar,
  };
}
