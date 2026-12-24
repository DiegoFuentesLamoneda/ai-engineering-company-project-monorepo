import type { ApiError } from "@/lib/api";
import { track } from "@/lib/telemetry";
import type {
  Asset,
  AssetEntryCreated,
  AssetExitCreated,
  Office,
  ProductCategory,
} from "@/types/inventory";

/**
 * Los eventos de inventario: traducen lo que responde la API a los nombres y
 * propiedades del plan (docs/telemetry/telemetry-plan.md, §6, eventos 1 a 7).
 *
 * Los formularios solo dicen qué ha pasado. Aquí se decide qué evento es y qué
 * viaja en él: el proveedor y el empleado no salen nunca, porque pueden ser
 * nombres de personas.
 */

type OrderType = "inbound" | "outbound";

const OFFICE_CODE: Record<Office, "valencia" | "miami"> = { Valencia: "valencia", Miami: "miami" };
/** Cada oficina paga en su moneda. */
export const OFFICE_CURRENCY: Record<Office, "EUR" | "USD"> = { Valencia: "EUR", Miami: "USD" };

/** Las propiedades comunes a todos los eventos de inventario. */
function materialOf(asset: Asset, quantity: number | null) {
  return {
    office: OFFICE_CODE[asset.office],
    product_id: asset.id,
    product_category: asset.product_category,
    programme_id: asset.programme_id,
    quantity,
    currency: OFFICE_CURRENCY[asset.office],
  };
}

/**
 * El plan exige categoría y programa en los eventos de una orden creada: sin
 * ellos no se puede responder "qué programa gasta más material".
 */
function isClassified(asset: Asset): asset is Asset & {
  product_category: ProductCategory;
  programme_id: string;
} {
  return asset.product_category !== null && asset.programme_id !== null;
}

/** La API ha guardado una entrada. */
export function trackEntryCreated(asset: Asset, entry: AssetEntryCreated): void {
  if (!isClassified(asset) || entry.unit_cost === null) return;
  const order = { order_id: entry.id, ...materialOf(asset, entry.quantity), unit_cost: entry.unit_cost };

  track("inbound_order_created", order);
  if (entry.cost_variance) track("kit_cost_variance_detected", { ...order, ...entry.cost_variance });
}

/** La API ha guardado una salida. */
export function trackExitCreated(asset: Asset, exit: AssetExitCreated): void {
  if (!isClassified(asset)) return;
  const order = { order_id: exit.id, ...materialOf(asset, exit.quantity) };

  track("outbound_order_created", { ...order, exit_type: exit.exit_type });
  if (exit.stock_alert) track("stock_threshold_triggered", { ...order, ...exit.stock_alert });
}

export interface FieldProblem {
  field: string;
  code: "missing" | "invalid" | "out_of_range" | "too_long" | "unexpected";
}

/** Los campos que el plan admite por su nombre. Cualquier otro va como "other". */
const KNOWN_FIELDS = ["asset_id", "quantity", "supplier", "exit_type", "assigned_to", "office"];

/**
 * Una orden no ha pasado la validación: del formulario ("client") o de la API
 * ("api"). Un evento por intento. Se cuenta qué campo falló, nunca lo escrito.
 */
export function trackOrderValidationFailed(
  orderType: OrderType,
  source: "client" | "api",
  asset: Asset | undefined,
  quantity: number | null,
  problems: FieldProblem[],
): void {
  // El material de oficina queda fuera de las métricas (R1 del plan).
  if (asset && asset.product_category === null) return;

  const material = asset
    ? materialOf(asset, quantity)
    : { office: null, product_id: null, product_category: null, programme_id: null, quantity, currency: null };
  const errors = problems
    .slice(0, 10)
    .map(({ field, code }) => ({ field: KNOWN_FIELDS.includes(field) ? field : "other", code }));

  track("order_validation_failed", {
    order_type: orderType,
    source,
    ...material,
    errors: errors.length > 0 ? errors : [{ field: "other", code: "invalid" }],
  });
}

/** Qué le pasa a un número que el formulario no acepta. */
export function numberProblem(field: string, text: string): FieldProblem {
  if (!text.trim()) return { field, code: "missing" };
  return { field, code: Number(text.replace(",", ".")) <= 0 ? "out_of_range" : "invalid" };
}

/**
 * La API ha dicho que no a una orden que el formulario daba por buena. Un 422
 * es un dato mal formado; un 400 o un 404, una regla de negocio. El resto (sin
 * conexión, 5xx) no habla de la orden y no se cuenta aquí.
 */
export function trackOrderFailed(
  orderType: OrderType,
  asset: Asset,
  quantity: number,
  error: ApiError,
): void {
  if (error.status === 422) {
    const problems = Object.keys(error.fieldErrors).map((field): FieldProblem => ({ field, code: "invalid" }));
    trackOrderValidationFailed(orderType, "api", asset, quantity, problems);
    return;
  }
  if (error.status !== 400 && error.status !== 404) return;
  if (asset.product_category === null) return;

  // "Insufficient stock for asset '…'. Available: 3, requested: 5." El texto
  // es literal del ticket NXV-0201, y es lo único que separa este 400 del de
  // oficina equivocada.
  const available = error.message.match(/^Insufficient stock.*Available: (\d+)/)?.[1];
  track("order_rejected", {
    order_type: orderType,
    ...materialOf(asset, quantity),
    ...(error.status === 404
      ? { reason: "product_not_found" }
      : available
        ? { reason: "insufficient_stock", available_stock: Number(available) }
        : { reason: "office_mismatch" }),
  });
}

/**
 * Alguien ha intentado escribir el stock a mano y la API lo ha frenado: 405 si
 * la ruta no existe, 422 si el campo no se admite.
 */
export function trackDirectStockEditRejected(
  method: string,
  path: string,
  status: number,
  stock: unknown,
): void {
  track("direct_stock_edit_rejected", {
    // Del activo solo se conoce su número, y solo si va en la ruta.
    office: null,
    product_id: Number(path.match(/\/products\/([1-9]\d*)/)?.[1]) || null,
    product_category: null,
    programme_id: null,
    quantity: Number.isInteger(stock) ? stock : null,
    currency: null,
    method,
    route: path.split("?")[0].replace(/\/\d+/g, "/{id}"),
    status_code: status,
  });
}
