import type { Metadata } from "next";
import TelemetryReportView from "@/components/TelemetryReportView";

export const metadata: Metadata = {
  title: "Telemetría · Backoffice · Nexova Solutions",
};

/** El informe técnico de la telemetría. La API solo lo da a los administradores. */
export default function TelemetryPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-white">Telemetría</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-400">
          Informe técnico de los últimos 7 días: cómo funciona el sistema, no cómo va el negocio.
          Se recalcula como mucho una vez por minuto.
        </p>
      </header>

      <TelemetryReportView />
    </div>
  );
}
