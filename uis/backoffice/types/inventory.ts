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

/**
 * Tipo de material segun la telemetria (requisito R1 del plan). No es
 * AssetCategory: un portatil es "hardware" y tambien equipo de incorporacion.
 */
export type ProductCategory = "training_kit" | "certification" | "onboarding_equipment";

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
  /** null: material de oficina, fuera de las metricas de programas. */
  product_category: ProductCategory | null;
  /** Programa o area que lo usa, por ejemplo "liderazgo-basico". */
  programme_id: string | null;
  /** Por debajo de este stock hay que reponer. */
  min_stock: number;
}

/**
 * Cuerpo de POST /inventory/orders/inbound. Sin user_uuid ni created_at: la
 * API los saca del token y del reloj. La oficina es la del activo.
 */
export interface AssetEntryInput {
  asset_id: number;
  quantity: number;
  supplier: string;
  office: Office;
  /** Lo pagado por unidad, en la moneda de la oficina. */
  unit_cost: number;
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
  /** El activo, en plano: la orden solo necesita nombrarlo. */
  asset_name: string;
  asset_sku: string;
}

/** Sin unit_cost: la lista de ordenes no lo devuelve. */
export type AssetEntry = Omit<AssetEntryInput, "unit_cost"> & OrderMeta;

export type AssetExit = AssetExitInput & OrderMeta;

/** El costo se aparta mas de threshold_pct de lo que se venia pagando. */
export interface CostVariance {
  baseline_unit_cost: number;
  variance_pct: number;
  threshold_pct: number;
  /** Cuantas entradas anteriores forman la media. */
  baseline_orders: number;
}

/** La salida ha dejado el activo por debajo de su minimo. */
export interface StockAlert {
  stock_after: number;
  min_stock: number;
}

/** Respuesta al registrar una entrada. */
export interface AssetEntryCreated extends AssetEntry {
  unit_cost: number | null;
  cost_variance: CostVariance | null;
}

/** Respuesta al registrar una salida. */
export interface AssetExitCreated extends AssetExit {
  stock_alert: StockAlert | null;
}

/**
 * GET /inventory/orders: dos listas, de la más reciente a la más antigua.
 * Separadas porque no tienen los mismos campos.
 */
export interface InventoryOrders {
  entries: AssetEntry[];
  exits: AssetExit[];
}
