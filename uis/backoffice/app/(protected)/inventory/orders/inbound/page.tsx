import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import AssetEntryForm from "@/components/AssetEntryForm";

export const metadata: Metadata = {
  title: "Registrar entrada de activos · Backoffice · Nexova Solutions",
};

/** Protegida por el AuthGuard del layout de (protected), como las demás. */
export default function InboundOrderPage() {
  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-10">
      <Link
        href="/inventory/products"
        className="text-sm text-acento-400 underline underline-offset-4 hover:text-acento-300"
      >
        ← Volver a los activos
      </Link>

      <header className="mt-4 mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-white">Registrar entrada de activos</h1>
        <p className="mt-1 text-sm text-slate-400">
          Una compra o entrega de proveedor recibida en Valencia o Miami. El stock sube al guardarla.
        </p>
      </header>

      {/* useSearchParams (?asset=) necesita una frontera de Suspense para prerenderizar. */}
      <Suspense fallback={<p className="text-sm text-slate-400">Cargando…</p>}>
        <AssetEntryForm />
      </Suspense>
    </div>
  );
}
