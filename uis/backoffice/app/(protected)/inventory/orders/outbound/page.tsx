import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import AssetExitForm from "@/components/AssetExitForm";

export const metadata: Metadata = {
  title: "Registrar salida de activos · Backoffice · Nexova Solutions",
};

/** Protegida por el AuthGuard del layout de (protected), como las demás. */
export default function OutboundOrderPage() {
  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-10">
      <Link
        href="/inventory/products"
        className="text-sm text-acento-400 underline underline-offset-4 hover:text-acento-300"
      >
        ← Volver a los activos
      </Link>

      <header className="mt-4 mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-white">Registrar salida de activos</h1>
        <p className="mt-1 text-sm text-slate-400">
          Una asignación a un empleado o un consumo. No se puede sacar más de lo que hay en stock.
        </p>
      </header>

      {/* useSearchParams (?asset=) necesita una frontera de Suspense para prerenderizar. */}
      <Suspense fallback={<p className="text-sm text-slate-400">Cargando…</p>}>
        <AssetExitForm />
      </Suspense>
    </div>
  );
}
