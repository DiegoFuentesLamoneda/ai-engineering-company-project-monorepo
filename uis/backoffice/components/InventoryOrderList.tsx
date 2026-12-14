"use client";

import { useInventoryOrders } from "@/hooks/useInventoryOrders";
import { formatearFechaHora } from "@/lib/format";
import {
  EXIT_TYPE_LABELS,
  OFFICE_LABELS,
  ORDER_KIND_BADGE_STYLES,
  ORDER_KIND_LABELS,
} from "@/lib/labels";
import type { InventoryOrderRow } from "@/hooks/useInventoryOrders";

/** Proveedor de una entrada; asignación o consumo de una salida. */
function Detalle({ row }: { row: InventoryOrderRow }) {
  if (row.kind === "entry") {
    return (
      <>
        <span className="text-slate-500">Proveedor:</span> {row.order.supplier ?? "—"}
      </>
    );
  }
  const salida = row.order;
  if (salida.exit_type === "allocation") {
    return (
      <>
        <span className="text-slate-500">Asignación a</span> {salida.assigned_to ?? "—"}
      </>
    );
  }
  return <>{EXIT_TYPE_LABELS[salida.exit_type] ?? salida.exit_type}</>;
}

/**
 * Historial de órdenes del inventario: solo lectura, sin borrar ni editar.
 * El stock es la suma de estas filas, así que una orden no se toca: si una
 * es errónea, se corrige con otra orden que la compense.
 */
export default function InventoryOrderList() {
  const { orders, totalEntries, totalExits, isLoading, error, recargar } = useInventoryOrders();

  if (isLoading) {
    return <p className="py-12 text-center text-sm text-slate-400">Cargando órdenes…</p>;
  }

  if (error) {
    return (
      <div role="alert" className="rounded-lg border border-red-800 bg-red-950 p-4 text-sm text-red-100">
        <p className="font-medium">No se ha podido cargar el historial</p>
        <p className="mt-1">{error}</p>
        <button
          type="button"
          onClick={recargar}
          className="mt-3 rounded-md border border-red-400 px-3 py-1.5 text-sm font-medium text-red-50 transition-colors hover:bg-red-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
        >
          Reintentar
        </button>
      </div>
    );
  }

  if (orders.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-slate-400">
        Todavía no se ha registrado ninguna entrada ni salida.
      </p>
    );
  }

  return (
    <>
      <p className="mb-3 text-sm text-slate-400">
        {orders.length} {orders.length === 1 ? "orden" : "órdenes"} ·{" "}
        <span className="text-emerald-300">
          {totalEntries} {totalEntries === 1 ? "entrada" : "entradas"}
        </span>{" "}
        ·{" "}
        <span className="text-orange-300">
          {totalExits} {totalExits === 1 ? "salida" : "salidas"}
        </span>
      </p>

      <div className="overflow-x-auto rounded-lg border border-marca-800 bg-marca-900 shadow-sm md:max-h-[calc(100vh-18rem)] md:overflow-y-auto">
        <table className="w-full border-collapse text-sm">
          <thead className="text-left text-slate-200">
            <tr>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Tipo</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Activo</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 text-right font-medium">Cantidad</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Detalle</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Oficina</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Fecha</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Registrada por</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((row) => {
              const { order } = row;
              const esEntrada = row.kind === "entry";

              return (
                // Entradas y salidas tienen ids independientes: la clave lleva el tipo.
                <tr key={`${row.kind}-${order.id}`} className="border-t border-marca-800 text-slate-200">
                  <td className="px-4 py-3">
                    {/* Color, flecha y texto: el tipo se lee de tres maneras. */}
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${ORDER_KIND_BADGE_STYLES[row.kind]}`}
                    >
                      <span aria-hidden="true">{esEntrada ? "↓" : "↑"}</span>
                      {ORDER_KIND_LABELS[row.kind]}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-medium text-white">{order.asset?.name ?? "—"}</span>
                    <span className="block font-mono text-xs text-slate-500">{order.asset?.sku ?? "—"}</span>
                  </td>
                  <td
                    className={`whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums ${
                      esEntrada ? "text-emerald-300" : "text-orange-300"
                    }`}
                  >
                    {esEntrada ? "+" : "−"}
                    {order.quantity ?? 0}
                  </td>
                  <td className="px-4 py-3">
                    <Detalle row={row} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {OFFICE_LABELS[order.office] ?? order.office ?? "—"}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {order.created_at ? formatearFechaHora(order.created_at) : "—"}
                  </td>
                  <td className="px-4 py-3">
                    {/* El user_uuid de la cuenta de TinyDB que la registró, tal cual. */}
                    <code className="font-mono text-xs text-slate-400">{order.user_uuid ?? "—"}</code>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
