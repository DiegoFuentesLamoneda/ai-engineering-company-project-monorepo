"use client";

import { useApiData } from "@/hooks/useApiData";
import { ApiError, getWeeklyPerformance } from "@/lib/api";
import type { WeeklyPerformance } from "@/types/reporting";

/** `report` es null si la semana pedida no se ha calculado: un 404 de la API, no un fallo. */
interface Respuesta {
  report: WeeklyPerformance | null;
}

async function pedir({ weekStart }: { weekStart?: string }): Promise<Respuesta> {
  try {
    return { report: await getWeeklyPerformance(weekStart) };
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return { report: null };
    throw e;
  }
}

/** El reporte de una semana. Sin `weekStart`, la calculada más reciente. */
export function useWeeklyPerformance(weekStart: string | undefined) {
  const { data, isLoading, error, recargar } = useApiData(pedir, { weekStart });
  return {
    report: data?.report ?? null,
    sinCalcular: data !== null && data.report === null,
    isLoading,
    error,
    recargar,
  };
}
