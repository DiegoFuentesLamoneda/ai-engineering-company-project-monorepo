"use client";

import { lazy, Suspense } from "react";
import IncidentUpload from "@/components/IncidentUpload";
import { useIncidentAnalysis } from "@/hooks/useIncidentAnalysis";

const cargarResultados = () => import("@/components/IncidentResults");

// El informe solo existe después de subir un CSV: no se descarga al abrir la
// página. Con lazy y no con next/dynamic, que pesa casi lo que se ahorra: ver
// CACHING_REPORT.md.
const IncidentResults = lazy(cargarResultados);

function ResultadosCargando() {
  return (
    <p
      role="status"
      className="rounded-lg border border-marca-800 bg-marca-900 px-4 py-6 text-center text-sm text-slate-300"
    >
      Preparando el resultado…
    </p>
  );
}

/** Subida del CSV, estados de carga y error, y el resultado. */
export default function IncidentAnalyzer() {
  const { analysis, fileName, isLoading, error, analyze } = useIncidentAnalysis();

  function analizar(file: File) {
    // A la vez que la API analiza, para no esperar primero a una y luego al
    // otro. Si falla no pasa nada: se vuelve a pedir al pintar el resultado.
    cargarResultados().catch(() => {});
    analyze(file);
  }

  return (
    <div className="space-y-8">
      <IncidentUpload onFile={analizar} disabled={isLoading} />

      {/* role="status" y role="alert": el lector de pantalla anuncia el cambio
          sin que la persona tenga que ir a buscarlo. */}
      {isLoading && (
        <p
          role="status"
          className="rounded-lg border border-marca-800 bg-marca-900 px-4 py-6 text-center text-sm text-slate-300"
        >
          Analizando <span className="break-all font-medium text-white">{fileName}</span>…
        </p>
      )}

      {!isLoading && error && (
        <div
          role="alert"
          className="rounded-lg border border-red-800 bg-red-950 p-4 text-sm text-red-100"
        >
          <p className="font-medium">No se ha podido analizar el fichero</p>
          <p className="mt-1">{error}</p>
        </div>
      )}

      {!isLoading && analysis && fileName && (
        <Suspense fallback={<ResultadosCargando />}>
          <IncidentResults analysis={analysis} fileName={fileName} />
        </Suspense>
      )}
    </div>
  );
}
