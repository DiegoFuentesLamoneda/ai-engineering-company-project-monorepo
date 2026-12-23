"use client";

import Link from "next/link";
import StockBadge, { StockLegend } from "@/components/StockBadge";
import { useAssets } from "@/hooks/useAssets";
import { stockLevel } from "@/lib/inventory";
import { ASSET_CATEGORY_LABELS, OFFICE_LABELS } from "@/lib/labels";

const ESTILO_ACCION =
  "rounded-md border px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400";

export default function AssetList() {
  const { assets, isLoading, error, recargar } = useAssets();

  if (isLoading) {
    return <p className="py-12 text-center text-sm text-slate-400">Cargando activos…</p>;
  }

  if (error) {
    return (
      <div role="alert" className="rounded-lg border border-red-800 bg-red-950 p-4 text-sm text-red-100">
        <p className="font-medium">No se han podido cargar los activos</p>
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

  if (assets.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-slate-400">
        Todavía no hay activos en el inventario.
      </p>
    );
  }

  const sinStock = assets.filter((a) => stockLevel(a.current_stock) === "out").length;
  const bajos = assets.filter((a) => stockLevel(a.current_stock) === "low").length;

  return (
    <>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm text-slate-400">
          {assets.length} {assets.length === 1 ? "activo" : "activos"}
          {sinStock > 0 && <span className="text-red-300"> · {sinStock} sin stock</span>}
          {bajos > 0 && (
            <span className="text-amber-300">
              {" "}
              · {bajos} con stock bajo
            </span>
          )}
        </p>
        <StockLegend />
      </div>

      <div className="overflow-x-auto rounded-lg border border-marca-800 bg-marca-900 shadow-sm md:max-h-[calc(100vh-20rem)] md:overflow-y-auto">
        <table className="w-full border-collapse text-sm">
          <thead className="text-left text-slate-200">
            <tr>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Activo</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Categoría</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Oficina</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">Stock actual</th>
              <th className="sticky top-0 z-10 bg-marca-800 px-4 py-3 font-medium">
                <span className="sr-only">Acciones</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {assets.map((asset) => {
              const stock = asset.current_stock ?? 0;

              return (
                <tr key={asset.id} className="border-t border-marca-800 text-slate-200 hover:bg-marca-800">
                  <td className="px-4 py-3">
                    <span className="font-medium text-white">{asset.name ?? "Sin nombre"}</span>
                    <span className="block font-mono text-xs text-slate-400">{asset.sku ?? "—"}</span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {ASSET_CATEGORY_LABELS[asset.category] ?? asset.category ?? "—"}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {OFFICE_LABELS[asset.office] ?? asset.office ?? "—"}
                  </td>
                  <td className="px-4 py-3">
                    <StockBadge stock={stock} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {/* El activo viaja en la URL: el formulario llega con él elegido. */}
                      <Link
                        href={`/inventory/orders/inbound?asset=${asset.id}`}
                        aria-label={`Registrar entrada de ${asset.name} (${asset.sku})`}
                        className={`${ESTILO_ACCION} border-emerald-600 text-emerald-100 hover:bg-emerald-900`}
                      >
                        + Entrada
                      </Link>
                      {/* Sin stock no se puede sacar nada: el botón se ve, pero apagado. */}
                      {stock > 0 ? (
                        <Link
                          href={`/inventory/orders/outbound?asset=${asset.id}`}
                          aria-label={`Registrar salida de ${asset.name} (${asset.sku})`}
                          className={`${ESTILO_ACCION} border-orange-600 text-orange-100 hover:bg-orange-900`}
                        >
                          − Salida
                        </Link>
                      ) : (
                        <span
                          aria-disabled="true"
                          title="Sin stock: registra antes una entrada"
                          className={`${ESTILO_ACCION} cursor-not-allowed border-marca-700 text-slate-400`}
                        >
                          − Salida
                        </span>
                      )}
                    </div>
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
