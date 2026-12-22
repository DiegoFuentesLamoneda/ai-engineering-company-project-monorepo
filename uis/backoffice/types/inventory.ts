/**
 * Contrato de la API de inventario (services/api, rutas /inventory), en
 * TypeScript. Es services/api/app/domains/inventory/schemas.py: si cambia
 * alli, se cambia aqui.
 *
 * Los nombres de entidad y de campo son literales del ticket NXV-0201
 * (docs/contexts/05-backend-development.es.md): Asset, AssetEntry, AssetExit.
 * Su texto en pantalla sale de lib/labels.ts.
 */

export type AssetCategory = "hardware" | "peripherals" | "office_supplies" | "training_materials";

/** Las dos oficinas conviven en las mismas tablas. */
export type Office = "Valencia" | "Miami";

/** allocation: asignado a un empleado. consumption: gastado (papel, cuadernos). */
export type ExitType = "allocation" | "consumption";

/** Un activo tal y como lo devuelve la API. */
export interface Asset {
  id: number;
  name: string;
  sku: string;
  category: AssetCategory;
  office: Office;
  /** Calculado por la API: entradas menos salidas. Nunca se envia. */
  current_stock: number;
}

/** Los datos del activo que acompañan a cada orden en GET /inventory/orders. */
export type AssetSummary = Omit<Asset, "current_stock">;

/**
 * Cuerpo de POST /inventory/orders/inbound. Sin user_uuid ni created_at: la
 * API los saca del token y del reloj. La oficina es la del activo.
 */
export interface AssetEntryInput {
  asset_id: number;
  quantity: number;
  supplier: string;
  office: Office;
}

/**
 * Cuerpo de POST /inventory/orders/outbound. assigned_to es obligatorio en
 * una asignación y null en un consumo: la API devuelve 422 si no.
 */
export interface AssetExitInput {
  asset_id: number;
  quantity: number;
  exit_type: ExitType;
  assigned_to: string | null;
  office: Office;
}

/** Campos que la API añade a cualquier orden al guardarla. */
interface OrderMeta {
  id: number;
  /** ISO 8601. */
  created_at: string;
  /** UUID de la cuenta que la registró (TinyDB). */
  user_uuid: string;
  asset: AssetSummary;
}

export type AssetEntry = AssetEntryInput & OrderMeta;

export type AssetExit = AssetExitInput & OrderMeta;

/**
 * GET /inventory/orders: dos listas, de la más reciente a la más antigua.
 * Separadas porque no tienen los mismos campos.
 */
export interface InventoryOrders {
  entries: AssetEntry[];
  exits: AssetExit[];
}
