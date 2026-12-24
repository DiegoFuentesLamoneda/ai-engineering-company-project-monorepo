"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { useReportWebVitals } from "next/web-vitals";
import { hasValidSession } from "@/lib/session";
import { track } from "@/lib/telemetry";
import { currentScreen, screenOf, sectionOf, type Screen } from "@/lib/telemetry-routes";

/** Dos avisos de la misma pantalla en menos tiempo son una sola visita. */
const SAME_VIEW_MS = 1_000;

// Fuera del componente: valen para toda la carga de la página.
let lastView: { screen: Screen; at: number } | null = null;
let loadedScreen: Screen | null = null;
let ttfb: number | null = null;

type ReportWebVitals = Parameters<typeof useReportWebVitals>[0];

/**
 * page_load_recorded: cuánto ha tardado la primera pantalla. El LCP llega con
 * el primer clic o al ocultar la página, cuando ya no puede cambiar.
 *
 * Es una constante, no una función dentro del componente: con una nueva en
 * cada render, Next volvería a dar las medidas anteriores.
 */
const reportLoad: ReportWebVitals = (metric) => {
  if (metric.name === "TTFB") ttfb = metric.value;
  // Volver con el botón "atrás" recupera la página de memoria: no es una carga.
  if (metric.name !== "LCP" || metric.navigationType === "back-forward-cache") return;
  track("page_load_recorded", {
    route: loadedScreen ?? currentScreen(),
    lcp_ms: Math.round(metric.value),
    ...(ttfb === null ? {} : { ttfb_ms: Math.round(ttfb) }),
  });
};

/**
 * Escucha lo que pasa en todas las pantallas: visitas y velocidad de carga.
 * Vive en el layout raíz y no pinta nada. Los errores sin gestionar se
 * escuchan antes, en instrumentation-client.ts.
 */
export default function TelemetryListener() {
  // Sin los parámetros de la URL: cambiar un filtro no es otra visita.
  const pathname = usePathname();

  useReportWebVitals(reportLoad);

  useEffect(() => {
    const screen = screenOf(pathname);
    loadedScreen ??= screen;

    const section = sectionOf(screen);
    // Sin sesión, estas pantallas mandan a /login sin llegar a verse.
    if (section !== "auth" && section !== "other" && !hasValidSession()) return;

    const now = Date.now();
    const previous = lastView;
    if (previous?.screen === screen && now - previous.at < SAME_VIEW_MS) return;
    lastView = { screen, at: now };
    track("page_viewed", {
      route: screen,
      section,
      ...(previous ? { previous_route: previous.screen } : {}),
    });
  }, [pathname]);

  return null;
}
