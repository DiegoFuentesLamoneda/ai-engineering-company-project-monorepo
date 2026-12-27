"use client";

import Link from "next/link";
import { AssignedToField, ExitQuantityField, ExitTypeFieldset, StockPanel } from "@/components/AssetExitFields";
import { AssetSelect, AssetsLoadError, OrderConfirmation, OrderError } from "@/components/InventoryFormParts";
import { useAssetExitForm } from "@/hooks/useAssetExitForm";

/**
 * Registro de una salida de activos (AssetExit): una asignación a un empleado
 * o un consumo. POST /inventory/orders/outbound.
 *
 * Tres cosas que pide el enunciado y dónde están:
 * 1. El stock del activo elegido se pide a la API al cambiar la selección
 *    (useAssetStock, dentro de useAssetExitForm) y se ve en StockPanel antes
 *    de escribir la cantidad.
 * 2. Si la cantidad supera ese stock, ExitQuantityField avisa antes de enviar.
 *    El aviso no bloquea el botón: el stock puede haber cambiado, y quien
 *    decide es la API.
 * 3. Su 400 por falta de stock sale junto al campo de cantidad, con el
 *    mensaje de la API, y el stock mostrado se actualiza.
 *
 * Este componente solo coloca las piezas: la lógica vive en useAssetExitForm
 * y cada bloque en AssetExitFields.
 */
export default function AssetExitForm() {
  const form = useAssetExitForm();

  if (form.errorActivos) {
    return <AssetsLoadError texto={form.errorActivos} onRetry={form.recargarActivos} />;
  }

  return (
    <form onSubmit={form.enviar} onChange={form.alCambiar} noValidate className="space-y-5">
      <OrderConfirmation texto={form.confirmacion} />

      <div className="grid gap-5 rounded-lg border border-marca-800 bg-marca-900 p-5 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <AssetSelect
            assets={form.assets}
            value={form.assetId}
            disabled={form.cargandoActivos}
            error={form.errores.asset_id}
            hintId="stock-panel"
            onChange={form.cambiarActivo}
          />
          {form.elegido && (
            <StockPanel
              asset={form.stock.asset}
              isLoading={form.stock.isLoading}
              error={form.stock.error}
              onRetry={form.stock.recargar}
            />
          )}
        </div>

        <ExitTypeFieldset value={form.tipo} onChange={form.cambiarTipo} error={form.errores.exit_type} />

        <ExitQuantityField
          value={form.cantidad}
          onChange={form.cambiarCantidad}
          error={form.errores.quantity}
          unidades={form.unidades}
          disponible={form.disponible}
          superaStock={form.superaStock}
          errorStockApi={form.errorStockApi}
        />

        {form.tipo === "allocation" && (
          <AssignedToField value={form.empleado} onChange={form.cambiarEmpleado} error={form.errores.assigned_to} />
        )}
      </div>

      <OrderError texto={form.errorGeneral} />

      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={form.enviando || form.cargandoActivos}
          className="rounded-md bg-acento-500 px-4 py-2 text-sm font-semibold text-marca-950 transition-colors hover:bg-acento-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {form.enviando ? "Registrando…" : "Registrar salida"}
        </button>
        <Link
          href="/inventory/products"
          className="rounded-md px-3 py-2 text-sm text-slate-300 underline underline-offset-4 hover:text-slate-100"
        >
          Cancelar
        </Link>
      </div>
    </form>
  );
}
