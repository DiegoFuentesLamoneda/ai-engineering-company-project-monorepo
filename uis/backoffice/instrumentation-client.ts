/**
 * Next.js ejecuta este archivo en el navegador antes de que arranque React:
 * así se recogen también los errores que impiden que la página arranque.
 */
import { captureError } from "@/lib/telemetry-errors";

window.addEventListener("error", (event) => {
  void captureError(
    "window_error",
    event.error,
    `${event.filename}:${event.lineno}:${event.colno}`,
  );
});

window.addEventListener("unhandledrejection", (event) => {
  void captureError("unhandled_rejection", event.reason);
});
