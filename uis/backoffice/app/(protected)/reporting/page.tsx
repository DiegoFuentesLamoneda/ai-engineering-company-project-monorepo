import type { Metadata } from "next";
import { Suspense } from "react";
import WeeklyPerformanceView from "@/components/WeeklyPerformanceView";

export const metadata: Metadata = {
  title: "Reporte semanal · Backoffice · Nexova Solutions",
};

/** El entregable del pipeline de negocio. La API solo lo da a los administradores. */
export default function ReportingPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          Reporte Semanal de Desempeño por Oficina y Programa
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-400">
          Cuánto invierte cada oficina en material de formación y cuánto llega a las personas, semana a
          semana.
        </p>
      </header>

      {/* useSearchParams necesita una frontera de Suspense para poder prerenderizar. */}
      <Suspense fallback={<p className="text-sm text-slate-400">Cargando…</p>}>
        <WeeklyPerformanceView />
      </Suspense>
    </div>
  );
}
