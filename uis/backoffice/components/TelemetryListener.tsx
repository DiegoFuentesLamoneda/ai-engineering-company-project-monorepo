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
let fcp: number | null = null;
/** Por qué pantallas se ha pasado y desde cuándo, con el reloj de las medidas. */
const visits: { screen: Screen; since: number }[] = [];

type ReportWebVitals = Parameters<typeof useReportWebVitals>[0];

/**
 * page_load_recorded: cuánto ha tardado la primera pantalla. El LCP llega con
 * el primer clic o al ocultar la página, cuando ya no puede cambiar.
 *
 * web_vital_recorded: si el contenido salta (CLS) y cuánto tarda en responder
 * a un clic (INP). Miden toda la visita y llegan al ocultar la página.
 *
 * Es una constante, no una función dentro del componente: con una nueva en
 * cada render, Next volvería a dar las medidas anteriores.
 */
const reportVitals: ReportWebVitals = (metric) => {
  if (metric.name === "TTFB") ttfb = metric.value;
  if (metric.name === "FCP") fcp = metric.value;
  if (metric.name === "CLS" || metric.name === "INP") {
    track("web_vital_recorded", {
      route: screenAt(worstMoment(metric.entries)),
      metric: metric.name === "CLS" ? "cls" : "inp",
      // El CLS suele ser menor que 1: redondearlo a entero lo borraría.
      value: metric.name === "CLS" ? Number(metric.value.toFixed(4)) : Math.round(metric.value),
      metric_id: metric.id,
    });
    return;
  }
  // Volver con el botón "atrás" recupera la página de memoria: no es una carga.
  if (metric.name !== "LCP" || metric.navigationType === "back-forward-cache") return;
  track("page_load_recorded", {
    route: loadedScreen ?? currentScreen(),
    lcp_ms: Math.round(metric.value),
    ...(ttfb === null ? {} : { ttfb_ms: Math.round(ttfb) }),
    ...(fcp === null ? {} : { fcp_ms: Math.round(fcp) }),
  });
};

/**
 * Cuándo ocurrió lo peor. Un CLS suma varios saltos seguidos, que pueden ser
 * de pantallas distintas: cuenta el mayor. En un INP todos son el mismo clic.
 */
function worstMoment(entries: PerformanceEntry[]): number | undefined {
  const size = (entry: PerformanceEntry) =>
    "value" in entry && typeof entry.value === "number" ? entry.value : 0;
  let worst = entries[0];
  for (const entry of entries) if (size(entry) > size(worst)) worst = entry;
  return worst?.startTime;
}

/** La pantalla que se veía en ese momento. Sin momento, la actual. */
function screenAt(time: number | undefined): Screen {
  if (time === undefined) return currentScreen();
  const visit = visits.findLast(({ since }) => since <= time);
  return visit?.screen ?? loadedScreen ?? currentScreen();
}

/**
 * Escucha lo que pasa en todas las pantallas: visitas y velocidad de carga.
 * Vive en el layout raíz y no pinta nada. Los errores sin gestionar se
 * escuchan antes, en instrumentation-client.ts.
 */
export default function TelemetryListener() {
  // Sin los parámetros de la URL: cambiar un filtro no es otra visita.
  const pathname = usePathname();

  useReportWebVitals(reportVitals);

  useEffect(() => {
    const screen = screenOf(pathname);
    loadedScreen ??= screen;
    visits.push({ screen, since: performance.now() });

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
