"use client";

import { useEffect, useRef } from "react";
import { track } from "@/lib/telemetry";

/** Lo que se espera tras la última tecla para contar una búsqueda. */
const SEARCH_DEBOUNCE_MS = 1_000;

/**
 * Qué filtros se usan en un listado (list_filtered). Quitar un filtro no
 * cuenta, y del buscador solo se dice que se usó: ahí se escriben nombres.
 */
export function useFilterTelemetry(listId: "candidates" | "incidents" | "suppliers") {
  const searchTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(searchTimer.current), []);

  return {
    chosen(filterName: string, value: string) {
      if (value) track("list_filtered", { list_id: listId, filter_name: filterName, filter_value: value });
    },
    searched(text: string) {
      window.clearTimeout(searchTimer.current);
      if (!text.trim()) return;
      searchTimer.current = window.setTimeout(
        () => track("list_filtered", { list_id: listId, filter_name: "search" }),
        SEARCH_DEBOUNCE_MS,
      );
    },
  };
}
