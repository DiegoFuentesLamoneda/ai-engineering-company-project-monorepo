import { ApiError, nexovaRequest } from "@/lib/api";
import { trackDirectStockEditRejected } from "@/lib/telemetry-inventory";
import type {
  Asset,
  AssetEntryCreated,
  AssetEntryInput,
  AssetExitCreated,
  AssetExitInput,
  InventoryOrders,
} from "@/types/inventory";

/**
 * Todas las llamadas a /inventory (ticket NXV-0201) pasan por aquí. Ningún
 * componente ni hook llama a fetch: usan estas funciones.
 *
 * Por debajo van por nexovaRequest() de lib/api.ts, que es la única puerta a
 * la API. De ahí sale lo que pide el enunciado sin repetirlo:
 * - la cabecera Authorization: Bearer <token>, leída de localStorage en cada
 *   petición (lib/session.ts);
 * - cualquier 4xx o 5xx se convierte en un ApiError con el mensaje del cuerpo
 *   de la respuesta, listo para enseñarlo. Por ejemplo, el 400 de stock
 *   insuficiente trae el texto literal del ticket;
 * - un 401 cierra la sesión y la guardia lleva a /login.
 */

/**
 * nexovaRequest() más un aviso: el stock solo cambia con órdenes. Si alguien
 * añade una pantalla que lo escriba a mano, la API la frena y queda apuntado.
 */
async function inventoryRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  try {
    return await nexovaRequest<T>(path, options);
  } catch (e) {
    if (e instanceof ApiError && (e.status === 405 || e.status === 422) && typeof options.body === "string") {
      const body: unknown = JSON.parse(options.body);
      if (typeof body === "object" && body !== null && "current_stock" in body) {
        trackDirectStockEditRejected(options.method ?? "POST", path, e.status, body.current_stock);
      }
    }
    throw e;
  }
}

// --- Activos ---

/** Todos los activos con su current_stock. */
export async function getAssets(): Promise<Asset[]> {
  const activos = await inventoryRequest<Asset[]>("/inventory/products");
  return activos ?? [];
}

/** Un activo con su stock de este momento. 404 si no existe. */
export function getAsset(id: number): Promise<Asset> {
  return inventoryRequest<Asset>(`/inventory/products/${id}`);
}

// --- Órdenes ---

/** Registra una entrada (entrega recibida). El stock sube al momento. */
export function createAssetEntry(input: AssetEntryInput): Promise<AssetEntryCreated> {
  return inventoryRequest<AssetEntryCreated>("/inventory/orders/inbound", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/**
 * Registra una salida (asignación o consumo). Si supera el stock, la API
 * responde 400 con «Insufficient stock for asset '…'. Available: …,
 * requested: ….» y no escribe nada.
 */
export function createAssetExit(input: AssetExitInput): Promise<AssetExitCreated> {
  return inventoryRequest<AssetExitCreated>("/inventory/orders/outbound", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** Todas las entradas y salidas, cada una con los datos de su activo. */
export async function getInventoryOrders(): Promise<InventoryOrders> {
  const ordenes = await inventoryRequest<InventoryOrders>("/inventory/orders");
  return { entries: ordenes?.entries ?? [], exits: ordenes?.exits ?? [] };
}

// --- Nivel de stock ---

export type StockLevel = "out" | "low" | "ok";

/**
 * Umbrales del código de color (decididos por Diego el 14/12/2026). El
 * ticket no los fija, así que son nuestros:
 *
 * | Stock   | Nivel | Color | Por qué                                        |
 * | ------- | ----- | ----- | ---------------------------------------------- |
 * | 0       | out   | rojo  | No se puede asignar ni consumir nada           |
 * | 1 a 5   | low   | ámbar | Cubre una incorporación pequeña: hay que pedir |
 * | 6 o más | ok    | verde | Margen para una semana normal                  |
 *
 * Uno solo para todas las categorías, para que operaciones lo entienda de un
 * vistazo. Si un día el papel necesita otro umbral, se cambia aquí.
 */
export const LOW_STOCK_MAX = 5;

export function stockLevel(stock: number): StockLevel {
  if (stock <= 0) return "out";
  if (stock <= LOW_STOCK_MAX) return "low";
  return "ok";
}
