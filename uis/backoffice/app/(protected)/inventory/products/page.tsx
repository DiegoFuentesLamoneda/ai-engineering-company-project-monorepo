import type { Metadata } from "next";
import Link from "next/link";
import AssetList from "@/components/AssetList";

export const metadata: Metadata = {
  title: "Activos del inventario · Backoffice · Nexova Solutions",
};

const ESTILO_SECUNDARIO =
  "rounded-md border border-marca-600 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-marca-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400";

/**
 * Página de activos. Vive en (protected): su layout pone el AuthGuard, y sin
 * sesión lleva a /login?next=/inventory/products.
 */
export default function InventoryProductsPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-6 py-10">
      <header className="mb-8 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Activos del inventario</h1>
          <p className="mt-1 text-sm text-slate-400">
            Equipos y materiales de Valencia y Miami. El stock es el neto de entradas menos salidas.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href="/inventory/orders" className={ESTILO_SECUNDARIO}>
            Historial de órdenes
          </Link>
          <Link href="/inventory/orders/outbound" className={ESTILO_SECUNDARIO}>
            Registrar salida
          </Link>
          <Link
            href="/inventory/orders/inbound"
            className="rounded-md bg-acento-500 px-4 py-2 text-sm font-semibold text-marca-950 transition-colors hover:bg-acento-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
          >
            Registrar entrada
          </Link>
        </div>
      </header>

      <AssetList />
    </div>
  );
}
