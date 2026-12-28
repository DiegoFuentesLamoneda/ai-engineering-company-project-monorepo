/**
 * De la dirección real a la pantalla: "/candidates/8f3a…" es "/candidates/[id]".
 *
 * A la telemetría solo llega la pantalla. La dirección real puede llevar el
 * identificador de una candidatura o, en /reset-password, un token.
 */

/** Las pantallas de docs/telemetry/event-schemas.json, sin las que llevan [id]. */
const STATIC_SCREENS = [
  "/",
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/account/profile",
  "/account/change-password",
  "/candidates",
  "/candidates/new",
  "/incidents",
  "/incidents/new",
  "/incidents/analyze",
  "/inventory/products",
  "/inventory/orders",
  "/inventory/orders/inbound",
  "/inventory/orders/outbound",
  "/suppliers",
  "/suppliers/new",
  "/telemetry",
  "/reporting",
] as const;

export type Screen =
  | (typeof STATIC_SCREENS)[number]
  | "/candidates/[id]"
  | "/candidates/[id]/edit"
  | "not_found";

export type Section =
  | "dashboard"
  | "candidates"
  | "incidents"
  | "suppliers"
  | "inventory"
  | "account"
  | "auth"
  | "other";

export function screenOf(pathname: string): Screen {
  const path = pathname.replace(/\/+$/, "") || "/";
  // Las fijas van primero: "/candidates/new" también encaja en [id].
  const fija = STATIC_SCREENS.find((screen) => screen === path);
  if (fija) return fija;
  if (/^\/candidates\/[^/]+$/.test(path)) return "/candidates/[id]";
  if (/^\/candidates\/[^/]+\/edit$/.test(path)) return "/candidates/[id]/edit";
  return "not_found";
}

/** La pantalla abierta en este momento. */
export function currentScreen(): Screen {
  return screenOf(window.location.pathname);
}

/** La sección del menú a la que pertenece una pantalla. */
export function sectionOf(screen: Screen): Section {
  if (screen === "/") return "dashboard";
  if (screen === "/telemetry" || screen === "/reporting" || screen === "not_found") return "other";
  const primera = screen.split("/")[1];
  switch (primera) {
    case "candidates":
    case "incidents":
    case "suppliers":
    case "inventory":
    case "account":
      return primera;
    default:
      return "auth";
  }
}
