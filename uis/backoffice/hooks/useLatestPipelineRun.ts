"use client";

import { useApiData } from "@/hooks/useApiData";
import { getLatestPipelineRun } from "@/lib/api";

/**
 * La última corrida del pipeline, o null si todavía no se sabe. También es null
 * si no ha habido ninguna o si la petición falla: es un dato de apoyo, y que
 * falte no puede tapar el reporte.
 */
export function useLatestPipelineRun() {
  return useApiData(getLatestPipelineRun, null).data;
}
