"use client";

import { useApiData } from "@/hooks/useApiData";
import { getTelemetryReport } from "@/lib/api";
import type { TelemetryReport } from "@/types/telemetry-report";

interface EstadoInforme {
  report: TelemetryReport | null;
  isLoading: boolean;
  error: string | null;
  recargar: () => void;
}

/** El informe técnico de los últimos 7 días: cargando, error y datos. */
export function useTelemetryReport(): EstadoInforme {
  const { data, isLoading, error, recargar } = useApiData(getTelemetryReport, null);
  return { report: data, isLoading, error, recargar };
}
