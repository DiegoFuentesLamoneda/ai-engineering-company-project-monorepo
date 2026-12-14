import type { Metadata } from "next";
import Link from "next/link";
import InventoryOrderList from "@/components/InventoryOrderList";

export const metadata: Metadata = {
  title: "Historial de órdenes · Backoffice · Nexova Solutions",
};

/** Solo lectura. Protegida por el AuthGuard del layout de (protected). */
export default function InventoryOrdersPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-6 py-10">
      <Link
        href="/inventory/products"
        className="text-sm text-acento-400 underline underline-offset-4 hover:text-acento-300"
      >
        ← Volver a los activos
      </Link>

      <header className="mt-4 mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-white">Historial de órdenes</h1>
        <p className="mt-1 text-sm text-slate-400">
          Todas las entradas y salidas de activos, de la más reciente a la más antigua. Solo lectura.
        </p>
      </header>

      <InventoryOrderList />
    </div>
  );
}
