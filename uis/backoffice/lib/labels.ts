import type { Stage, Status } from "@/types/candidate";
import type {
  IncidentCategory,
  IncidentRule,
  IncidentStatus,
  SatisfactionScore,
} from "@/types/incident";
import type {
  Branch,
  IncidentManagerCategory,
  IncidentManagerStatus,
  IncidentOrigin,
} from "@/types/incident-manager";
import type { Category, Country, SupplierStatus } from "@/types/supplier";
import type { AssetCategory, ExitType, Office } from "@/types/inventory";
import type { ReportOffice } from "@/types/reporting";
import type { TelemetryEventType } from "@/types/telemetry-report";
import type { StockLevel } from "@/lib/inventory";
import type { Screen } from "@/lib/telemetry-routes";

/**
 * Etiquetas visibles en la interfaz.
 * Los valores crudos de la API nunca se muestran al usuario.
 */
export const STATUS_LABELS: Record<Status, string> = {
  received: "Recibida",
  in_progress: "En proceso",
  selected: "Seleccionada",
  discarded: "Descartada",
};

export const STAGE_LABELS: Record<Stage, string> = {
  pending: "Pendiente de revisión",
  review: "En revisión",
  personal_interview: "Entrevista personal",
  technical_interview: "Entrevista técnica",
  offer_presented: "Oferta presentada",
};

/**
 * Color del distintivo de cada estado. Vive junto a las etiquetas porque es
 * la misma decision de dominio: como se presenta un estado al usuario.
 */
export const STATUS_BADGE_STYLES: Record<Status, string> = {
  received: "bg-slate-700 text-slate-200",
  in_progress: "bg-marca-600 text-white",
  selected: "bg-emerald-700 text-emerald-50",
  discarded: "bg-red-900 text-red-100",
};

/** Orden en el que se muestran en los desplegables de filtro. */
export const STATUS_VALUES: Status[] = [
  "received",
  "in_progress",
  "selected",
  "discarded",
];

export const STAGE_VALUES: Stage[] = [
  "pending",
  "review",
  "personal_interview",
  "technical_interview",
  "offer_presented",
];

// --- Incidencias de soporte (docs/contexts/proyectos/incidents-file-analysis.es.md) ---

/** Las descripciones de la tabla "Categorías válidas" del briefing. */
export const INCIDENT_CATEGORY_LABELS: Record<IncidentCategory, string> = {
  TECHNICAL: "Problema técnico",
  BILLING: "Facturación",
  ACCESS: "Acceso, login o permisos",
  HR_QUERY: "Consulta de RR. HH.",
  COMPLAINT: "Queja formal",
};

export const INCIDENT_STATUS_LABELS: Record<IncidentStatus, string> = {
  OPEN: "Abierto",
  CLOSED: "Cerrado",
  DISCARDED: "Descartado",
};

/**
 * Las siete primeras son la tabla "Reglas de registros inválidos" del briefing.
 * Las tres últimas cubren los campos obligatorios que esa tabla no menciona.
 */
export const INCIDENT_RULE_LABELS: Record<IncidentRule, string> = {
  missing_client_company: "Falta la empresa cliente",
  invalid_category: "Categoría vacía o no válida",
  invalid_description: "Descripción vacía o de menos de 5 caracteres",
  invalid_agent_id: "Agente vacío o sin el formato AGT-XX",
  invalid_email: "Email del cliente vacío o no válido",
  closed_without_score: "Ticket cerrado sin puntuación",
  score_out_of_range: "Puntuación fuera de rango (1-5)",
  invalid_ticket_id: "Identificador vacío o sin el formato NXV-XXXXXX",
  invalid_date: "Fecha vacía o no válida",
  invalid_status: "Estado vacío o no válido",
};

export const SATISFACTION_SCORE_LABELS: Record<SatisfactionScore, string> = {
  1: "Muy insatisfecho",
  2: "Insatisfecho",
  3: "Neutral",
  4: "Satisfecho",
  5: "Muy satisfecho",
};

// --- Directorio de proveedores (docs/contexts/proyectos/supplier-directory.es.md) ---
// El BRIEFING solo da los valores en ingles. Estas etiquetas las aprobo Diego
// el 11/11/2026; "activo" y "suspendido" son las palabras del propio BRIEFING.

export const COUNTRY_LABELS: Record<Country, string> = {
  Spain: "España",
  USA: "Estados Unidos",
};

export const CATEGORY_LABELS: Record<Category, string> = {
  job_boards: "Portales de empleo",
  ats_software: "Software ATS",
  assessment_tools: "Herramientas de evaluación",
  training_platforms: "Plataformas de formación",
  payroll_and_hr_software: "Nóminas y software de RR. HH.",
  video_interview: "Entrevistas por vídeo",
  background_check: "Verificación de antecedentes",
  office_and_facilities: "Oficina e instalaciones",
  it_and_software_licenses: "Licencias de IT y software",
};

export const SUPPLIER_STATUS_LABELS: Record<SupplierStatus, string> = {
  active: "Activo",
  suspended: "Suspendido",
};

export const SUPPLIER_STATUS_BADGE_STYLES: Record<SupplierStatus, string> = {
  active: "bg-emerald-700 text-emerald-50",
  suspended: "bg-red-900 text-red-100",
};

/** Orden en desplegables y casillas: el del BRIEFING. */
export const COUNTRY_VALUES: Country[] = ["Spain", "USA"];

export const CATEGORY_VALUES: Category[] = [
  "job_boards",
  "ats_software",
  "assessment_tools",
  "training_platforms",
  "payroll_and_hr_software",
  "video_interview",
  "background_check",
  "office_and_facilities",
  "it_and_software_licenses",
];

export const SUPPLIER_STATUS_VALUES: SupplierStatus[] = ["active", "suspended"];

// --- Gestor de incidencias (docs/contexts/proyectos/centralized-incident-manager.es.md) ---
// Las sedes son la tabla "Oficinas de Nexova" del briefing, literal. El
// briefing no da nombre corto a estados, categorías ni orígenes: estas
// etiquetas las aprobó Diego el 19/11/2026.

export const BRANCH_LABELS: Record<Branch, string> = {
  central: "Central — Sede Valencia",
  valencia_operations: "Valencia — Operaciones",
  miami_office: "Miami Office",
  remote: "Remoto (empleado sin sede fija)",
};

export const MANAGER_CATEGORY_LABELS: Record<IncidentManagerCategory, string> = {
  technical_failure: "Fallo técnico",
  process_error: "Error de proceso",
  client_complaint: "Queja de cliente",
  candidate_issue: "Incidencia con candidato",
  staff_issue: "Incidencia de personal (RR. HH.)",
  sla_breach: "Incumplimiento de SLA",
  data_quality: "Calidad de datos",
  other: "Otra",
};

/** La descripción de cada categoría, literal del briefing: la ayuda del formulario. */
export const MANAGER_CATEGORY_DESCRIPTIONS: Record<IncidentManagerCategory, string> = {
  technical_failure:
    "Fallo de sistema o herramienta tecnológica (ATS, HubSpot, Zendesk, infraestructura)",
  process_error:
    "Error en un proceso operativo: selección, incorporación, formación, facturación",
  client_complaint:
    "Queja o reclamación de un cliente corporativo sobre el servicio prestado",
  candidate_issue:
    "Problema reportado por o relacionado con un candidato en proceso de selección",
  staff_issue: "Incidencia interna de RRHH: ausencia, conflicto, accidente, baja",
  sla_breach: "Incumplimiento de SLA comprometido con un cliente",
  data_quality: "Error o inconsistencia en datos de candidatos, clientes o reportes",
  other: "Cualquier incidencia que no encaje en las categorías anteriores",
};

export const ORIGIN_LABELS: Record<IncidentOrigin, string> = {
  customer: "Cliente corporativo",
  branch: "Personal de una oficina",
  internal: "Detección interna",
};

/** Cuándo se usa cada origen, literal del briefing. */
export const ORIGIN_DESCRIPTIONS: Record<IncidentOrigin, string> = {
  customer: "Reportada por un cliente corporativo (empresa que contrata servicios de Nexova)",
  branch: "Reportada por personal de una de las oficinas de Nexova",
  internal: "Detectada internamente por tecnología, operaciones o dirección",
};

export const MANAGER_STATUS_LABELS: Record<IncidentManagerStatus, string> = {
  open: "Abierta",
  in_progress: "En curso",
  resolved: "Resuelta",
  discarded: "Descartada",
};

/** Orden en desplegables y filtros: el del briefing. */
export const BRANCH_VALUES: Branch[] = ["central", "valencia_operations", "miami_office", "remote"];

export const MANAGER_CATEGORY_VALUES: IncidentManagerCategory[] = [
  "technical_failure",
  "process_error",
  "client_complaint",
  "candidate_issue",
  "staff_issue",
  "sla_breach",
  "data_quality",
  "other",
];

export const ORIGIN_VALUES: IncidentOrigin[] = ["customer", "branch", "internal"];

export const MANAGER_STATUS_VALUES: IncidentManagerStatus[] = [
  "open",
  "in_progress",
  "resolved",
  "discarded",
];

export const MANAGER_STATUS_BADGE_STYLES: Record<IncidentManagerStatus, string> = {
  open: "bg-slate-700 text-slate-100",
  in_progress: "bg-marca-600 text-white",
  resolved: "bg-emerald-700 text-emerald-50",
  discarded: "bg-red-900 text-red-100",
};

/**
 * El ciclo de vida del briefing: a qué estados puede pasar cada uno. Resuelta
 * y Descartada son finales. Quien decide es la API (ALLOWED_TRANSITIONS); aquí
 * solo sirve para no ofrecer en la lista un cambio que rechazaría.
 */
export const MANAGER_STATUS_TRANSITIONS: Record<IncidentManagerStatus, IncidentManagerStatus[]> = {
  open: ["in_progress", "discarded"],
  in_progress: ["resolved", "discarded"],
  resolved: [],
  discarded: [],
};

/** La categoría crítica del briefing: tiene filtro directo y se marca en la lista. */
export const SLA_BREACH_CATEGORY: IncidentManagerCategory = "sla_breach";

// --- Inventario (docs/contexts/05-backend-development.es.md, ticket NXV-0201) ---
// "Activo", "entrada de activos", "salida de activos", "asignación" y
// "consumo" son las palabras del propio ticket. Las categorías solo vienen en
// inglés: estas etiquetas las aprobó Diego el 14/12/2026.

export const ASSET_CATEGORY_LABELS: Record<AssetCategory, string> = {
  hardware: "Hardware",
  peripherals: "Periféricos",
  office_supplies: "Material de oficina",
  training_materials: "Material de formación",
};

export const OFFICE_LABELS: Record<Office, string> = {
  Valencia: "Valencia",
  Miami: "Miami",
};

export const EXIT_TYPE_LABELS: Record<ExitType, string> = {
  allocation: "Asignación a un empleado",
  consumption: "Consumo",
};

/** Qué es cada tipo, para la ayuda del formulario de salida. */
export const EXIT_TYPE_DESCRIPTIONS: Record<ExitType, string> = {
  allocation: "El activo pasa a un empleado (un portátil, un ratón).",
  consumption: "El material se gasta y no vuelve (papel, cuadernos).",
};

/** Orden en desplegables: el del ticket. */
export const ASSET_CATEGORY_VALUES: AssetCategory[] = [
  "hardware",
  "peripherals",
  "office_supplies",
  "training_materials",
];

export const EXIT_TYPE_VALUES: ExitType[] = ["allocation", "consumption"];

/** Los umbrales de cada nivel están en lib/inventory.ts (stockLevel). */
export const STOCK_LEVEL_LABELS: Record<StockLevel, string> = {
  out: "Sin stock",
  low: "Stock bajo",
  ok: "Disponible",
};

export const STOCK_LEVEL_BADGE_STYLES: Record<StockLevel, string> = {
  out: "bg-red-900 text-red-100",
  low: "bg-amber-700 text-amber-50",
  ok: "bg-emerald-700 text-emerald-50",
};

/** Entradas y salidas en el historial: el color repite el de la acción. */
export const ORDER_KIND_LABELS = { entry: "Entrada", exit: "Salida" } as const;

export const ORDER_KIND_BADGE_STYLES = {
  entry: "bg-emerald-800 text-emerald-50",
  exit: "bg-orange-800 text-orange-50",
} as const;

// --- Informe técnico de telemetría (docs/telemetry/telemetry-plan.md) ---

export const TELEMETRY_EVENT_LABELS: Record<TelemetryEventType, string> = {
  inbound_order_created: "Entrada de activos registrada",
  outbound_order_created: "Salida de activos registrada",
  stock_threshold_triggered: "Stock por debajo del mínimo",
  direct_stock_edit_rejected: "Edición directa del stock rechazada",
  kit_cost_variance_detected: "Desviación en el costo del kit",
  order_validation_failed: "Orden con datos no válidos",
  order_rejected: "Orden rechazada",
  product_created: "Activo creado",
  supplier_rate_updated: "Tarifa de proveedor actualizada",
  incident_file_analyzed: "CSV de incidencias analizado",
  incident_file_rejected: "CSV de incidencias rechazado",
  incident_status_changed: "Cambio de estado de una incidencia",
  login_succeeded: "Inicio de sesión correcto",
  login_failed: "Inicio de sesión fallido",
  session_expired: "Sesión caducada",
  access_denied: "Acceso denegado",
  password_reset_requested: "Restablecimiento de contraseña pedido",
  api_latency_recorded: "Latencia de la API",
  page_load_recorded: "Carga de pantalla medida",
  cache_lookup_recorded: "Consulta a la caché",
  web_vital_recorded: "Métrica web medida",
  frontend_error_captured: "Error en el navegador",
  api_error_recorded: "Error de la API",
  api_request_failed: "Petición a la API fallida",
  page_viewed: "Pantalla vista",
  form_started: "Formulario empezado",
  form_abandoned: "Formulario abandonado",
  list_filtered: "Listado filtrado",
};

// --- Reporte semanal de negocio (docs/contexts/06b-data-pipelines.es.md) ---

export const REPORT_OFFICE_LABELS: Record<ReportOffice, string> = {
  valencia: "Valencia",
  miami: "Miami",
};

/** El orden de las columnas del reporte: el del BRIEFING. */
export const REPORT_OFFICE_VALUES: ReportOffice[] = ["valencia", "miami"];

const PROGRAMME_LABELS: Partial<Record<string, string>> = {
  onboarding: "Incorporación",
  "liderazgo-basico": "Liderazgo básico",
  "ventas-b2b": "Ventas B2B",
};

/** Los programas no son una lista cerrada: uno nuevo se lee sin guiones, "gestion-equipos" -> "Gestion equipos". */
export function programmeLabel(id: string): string {
  const texto = id.replaceAll("-", " ");
  return PROGRAMME_LABELS[id] ?? texto.charAt(0).toUpperCase() + texto.slice(1);
}

const SCREENS: Record<Screen, string> = {
  "/": "Panel",
  "/login": "Entrar",
  "/register": "Crear cuenta",
  "/forgot-password": "Contraseña olvidada",
  "/reset-password": "Contraseña nueva",
  "/account/profile": "Mi perfil",
  "/account/change-password": "Cambiar la contraseña",
  "/candidates": "Candidaturas",
  "/candidates/new": "Nueva candidatura",
  "/candidates/[id]": "Detalle de una candidatura",
  "/candidates/[id]/edit": "Edición de una candidatura",
  "/incidents": "Incidencias",
  "/incidents/new": "Nueva incidencia",
  "/incidents/analyze": "Análisis del CSV de incidencias",
  "/inventory/products": "Activos",
  "/inventory/orders": "Historial de órdenes",
  "/inventory/orders/inbound": "Entrada de activos",
  "/inventory/orders/outbound": "Salida de activos",
  "/suppliers": "Proveedores",
  "/suppliers/new": "Nuevo proveedor",
  "/telemetry": "Telemetría",
  "/reporting": "Reporte semanal",
  not_found: "Página no encontrada",
};

/** La API no comprueba la ruta de cada evento: puede llegar una que no esté aquí. */
export const SCREEN_LABELS: Partial<Record<string, string>> = SCREENS;
