import { INPUT_CLASS } from "@/components/FormField";
import { FieldError, LABEL_CLASS, Required } from "@/components/InventoryFormParts";
import StockBadge from "@/components/StockBadge";
import { EXIT_TYPE_DESCRIPTIONS, EXIT_TYPE_LABELS, EXIT_TYPE_VALUES, OFFICE_LABELS } from "@/lib/labels";
import type { Asset, ExitType } from "@/types/inventory";

/**
 * Los bloques del formulario de salida (AssetExitForm). Solo pintan: los
 * valores, los errores y qué hacer al cambiar llegan por props desde
 * useAssetExitForm.
 */

interface StockPanelProps {
  asset: Asset | null;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}

/**
 * El stock del activo elegido, recién pedido a la API. Su id lo enlaza el
 * aria-describedby del desplegable de activo.
 */
export function StockPanel({ asset, isLoading, error, onRetry }: StockPanelProps) {
  return (
    <div
      id="stock-panel"
      aria-live="polite"
      className="mt-3 rounded-md border border-marca-700 bg-marca-950 px-3 py-2 text-sm"
    >
      {isLoading && !asset && <p className="text-slate-400">Consultando el stock…</p>}
      {error && (
        <p className="text-red-200">
          No se ha podido consultar el stock: {error}{" "}
          <button type="button" onClick={onRetry} className="underline underline-offset-4 hover:text-white">
            Reintentar
          </button>
        </p>
      )}
      {asset && (
        <p className="flex flex-wrap items-center gap-2 text-slate-300">
          Stock disponible: <StockBadge stock={asset.current_stock} inline />
          <span aria-hidden="true">·</span>
          Oficina: <span className="text-slate-100">{OFFICE_LABELS[asset.office]}</span>
        </p>
      )}
    </div>
  );
}

interface ExitTypeFieldsetProps {
  value: ExitType | "";
  onChange: (valor: ExitType) => void;
  error?: string;
}

/** Asignación a un empleado o consumo, cada uno con su explicación. */
export function ExitTypeFieldset({ value, onChange, error }: ExitTypeFieldsetProps) {
  return (
    <fieldset className="sm:col-span-2" aria-describedby={error ? "exit_type-error" : undefined}>
      <legend className={LABEL_CLASS}>
        Tipo de salida
        <Required />
      </legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {EXIT_TYPE_VALUES.map((valor) => (
          <label
            key={valor}
            className="flex cursor-pointer gap-3 rounded-md border border-marca-700 px-3 py-2 text-sm text-slate-200 has-[:checked]:border-acento-500 has-[:checked]:bg-marca-800"
          >
            <input
              type="radio"
              name="exit_type"
              value={valor}
              checked={value === valor}
              onChange={() => onChange(valor)}
              className="mt-0.5 accent-acento-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
            />
            <span>
              <span className="block font-medium">{EXIT_TYPE_LABELS[valor]}</span>
              <span className="block text-xs text-slate-400">{EXIT_TYPE_DESCRIPTIONS[valor]}</span>
            </span>
          </label>
        ))}
      </div>
      <FieldError id="exit_type" texto={error} />
    </fieldset>
  );
}

interface ExitQuantityFieldProps {
  value: string;
  onChange: (valor: string) => void;
  error?: string;
  /** Las unidades pedidas y las disponibles, para el aviso; null si no se saben. */
  unidades: number | null;
  disponible: number | null;
  superaStock: boolean;
  /** El 400 de la API por falta de stock, literal. */
  errorStockApi: string | null;
}

/**
 * La cantidad con sus tres mensajes posibles, en este orden: el error de
 * validación, el 400 de la API y el aviso de que supera el stock. El aviso
 * se oculta cuando ya hay un 400: el 400 dice lo mismo, y con la cifra real.
 */
export function ExitQuantityField({
  value,
  onChange,
  error,
  unidades,
  disponible,
  superaStock,
  errorStockApi,
}: ExitQuantityFieldProps) {
  const avisar = superaStock && !errorStockApi;
  const descripcion =
    [error && "quantity-error", errorStockApi && "quantity-api-error", avisar && "quantity-warning"]
      .filter(Boolean)
      .join(" ") || undefined;

  return (
    <div>
      <label htmlFor="quantity" className={LABEL_CLASS}>
        Unidades asignadas o consumidas
        <Required />
      </label>
      <input
        id="quantity"
        type="number"
        inputMode="numeric"
        min="1"
        step="1"
        value={value}
        placeholder="1"
        aria-invalid={Boolean(error || errorStockApi)}
        aria-describedby={descripcion}
        onChange={(evento) => onChange(evento.target.value)}
        className={INPUT_CLASS}
      />
      <FieldError id="quantity" texto={error} />

      {avisar && (
        <p
          id="quantity-warning"
          className="mt-1 rounded border border-amber-700 bg-amber-950 px-2 py-1 text-xs text-amber-100"
        >
          ⚠ Pides {unidades} y hay {disponible} disponibles. La API rechazará esta salida.
        </p>
      )}

      {errorStockApi && (
        <div
          id="quantity-api-error"
          role="alert"
          className="mt-1 rounded border border-red-800 bg-red-950 px-2 py-1 text-xs text-red-100"
        >
          <p className="font-medium">No hay stock suficiente. La salida no se ha registrado.</p>
          <p className="mt-0.5 font-mono text-red-200">{errorStockApi}</p>
        </div>
      )}
    </div>
  );
}

interface AssignedToFieldProps {
  value: string;
  onChange: (valor: string) => void;
  error?: string;
}

/** El empleado que recibe el activo. Solo se muestra en una asignación. */
export function AssignedToField({ value, onChange, error }: AssignedToFieldProps) {
  return (
    <div>
      <label htmlFor="assigned_to" className={LABEL_CLASS}>
        Asignado a
        <Required />
      </label>
      <input
        id="assigned_to"
        type="text"
        maxLength={200}
        value={value}
        placeholder="Lucía Ferrer"
        aria-invalid={Boolean(error)}
        aria-describedby={error ? "assigned_to-error" : "assigned_to-hint"}
        onChange={(evento) => onChange(evento.target.value)}
        className={INPUT_CLASS}
      />
      {error ? (
        <FieldError id="assigned_to" texto={error} />
      ) : (
        <p id="assigned_to-hint" className="mt-1 text-xs text-slate-400">
          Nombre o ID del empleado que recibe el activo.
        </p>
      )}
    </div>
  );
}
