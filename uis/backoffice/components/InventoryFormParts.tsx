import Link from "next/link";
import { INPUT_CLASS } from "@/components/FormField";
import { OFFICE_LABELS } from "@/lib/labels";
import type { Asset } from "@/types/inventory";

/**
 * Piezas comunes de los formularios de entrada y de salida del inventario.
 */

export const LABEL_CLASS = "mb-1 block text-xs uppercase tracking-wide text-slate-400";

export function Required() {
  return (
    <span className="ml-1 text-acento-400" aria-hidden="true">
      *
    </span>
  );
}

/** El error bajo un campo. El id lo enlaza el aria-describedby del input. */
export function FieldError({ id, texto }: { id: string; texto?: string }) {
  if (!texto) return null;
  return (
    <p id={`${id}-error`} className="mt-1 text-xs text-red-300">
      {texto}
    </p>
  );
}

/**
 * El nombre que se ve en el desplegable. Hay dos «Portátil 14" Business»
 * (uno por oficina): el SKU y la oficina los distinguen.
 */
export function assetOptionLabel(asset: Asset): string {
  return `${asset.name} · ${asset.sku} · ${OFFICE_LABELS[asset.office] ?? asset.office}`;
}

interface AssetSelectProps {
  assets: Asset[];
  /** El id del activo como texto; "" es «sin elegir». */
  value: string;
  onChange: (valor: string) => void;
  disabled?: boolean;
  error?: string;
  /** Id del texto de ayuda bajo el desplegable, si lo hay. */
  hintId?: string;
}

/** El selector de activo: por nombre, nunca un ID que haya que escribir. */
export function AssetSelect({ assets, value, onChange, disabled, error, hintId }: AssetSelectProps) {
  return (
    <div>
      <label htmlFor="asset_id" className={LABEL_CLASS}>
        Activo
        <Required />
      </label>
      <select
        id="asset_id"
        value={value}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? "asset_id-error" : hintId}
        onChange={(evento) => onChange(evento.target.value)}
        className={`${INPUT_CLASS} disabled:opacity-60`}
      >
        <option value="">{disabled ? "Cargando activos…" : "Elige un activo"}</option>
        {assets.map((asset) => (
          <option key={asset.id} value={String(asset.id)}>
            {assetOptionLabel(asset)}
          </option>
        ))}
      </select>
      <FieldError id="asset_id" texto={error} />
    </div>
  );
}

/**
 * Error general del formulario. role="alert" lo anuncia al aparecer: no basta
 * con la consola, quien registra la orden tiene que verlo.
 */
export function OrderError({ texto }: { texto: string | null }) {
  return (
    <div aria-live="assertive">
      {texto && (
        <p
          role="alert"
          className="rounded-md border border-red-800 bg-red-950 px-3 py-2 text-sm text-red-100"
        >
          {texto}
        </p>
      )}
    </div>
  );
}

/** La confirmación tras guardar, con el camino a lo siguiente que se suele hacer. */
export function OrderConfirmation({ texto }: { texto: string | null }) {
  return (
    <div aria-live="polite">
      {texto && (
        <div className="rounded-md border border-emerald-700 bg-emerald-950 px-3 py-2 text-sm text-emerald-50">
          <p className="font-medium">{texto}</p>
          <p className="mt-1 text-emerald-200">
            <Link href="/inventory/products" className="underline underline-offset-4 hover:text-white">
              Ver los activos
            </Link>
            {" · "}
            <Link href="/inventory/orders" className="underline underline-offset-4 hover:text-white">
              Ver el historial de órdenes
            </Link>
          </p>
        </div>
      )}
    </div>
  );
}

/** «Cargando…» o el error de la lista de activos, con su «Reintentar». */
export function AssetsLoadError({ texto, onRetry }: { texto: string; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-lg border border-red-800 bg-red-950 p-4 text-sm text-red-100">
      <p className="font-medium">No se han podido cargar los activos</p>
      <p className="mt-1">{texto}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-md border border-red-400 px-3 py-1.5 text-sm font-medium text-red-50 transition-colors hover:bg-red-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
      >
        Reintentar
      </button>
    </div>
  );
}

/** Una cantidad válida: entero mayor que cero. La API exige lo mismo (gt=0). */
export function parseQuantity(texto: string): number | null {
  if (!/^\d+$/.test(texto.trim())) return null;
  const n = Number(texto);
  return n > 0 ? n : null;
}
