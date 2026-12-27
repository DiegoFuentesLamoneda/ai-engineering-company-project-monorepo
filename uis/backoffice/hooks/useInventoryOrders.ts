"use client";

import { useApiData } from "@/hooks/useApiData";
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

/** Junta las dos listas en una, de la orden más reciente a la más antigua. */
async function pedirHistorial() {
  const { entries, exits } = await getInventoryOrders();

  const orders: InventoryOrderRow[] = [
    ...entries.map((order) => ({ kind: "entry" as const, order })),
    ...exits.map((order) => ({ kind: "exit" as const, order })),
  ];
  // A igual fecha, la de id mayor primero: es la que se guardó después.
  orders.sort((a, b) => instante(b) - instante(a) || b.order.id - a.order.id);

  return { orders, totalEntries: entries.length, totalExits: exits.length };
}

/** Todas las órdenes del inventario, de la más reciente a la más antigua. */
export function useInventoryOrders(): EstadoHistorial {
  const { data, isLoading, error, recargar } = useApiData(pedirHistorial, null);
  return {
    orders: data?.orders ?? [],
    totalEntries: data?.totalEntries ?? 0,
    totalExits: data?.totalExits ?? 0,
    isLoading,
    error,
    recargar,
  };
}
