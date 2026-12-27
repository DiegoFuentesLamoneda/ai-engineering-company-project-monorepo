"use client";

import { useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { INPUT_CLASS } from "@/components/FormField";
import {
  AssetSelect,
  AssetsLoadError,
  FieldError,
  LABEL_CLASS,
  OrderConfirmation,
  OrderError,
  Required,
  parseQuantity,
  parseUnitCost,
} from "@/components/InventoryFormParts";
import StockBadge from "@/components/StockBadge";
import { useAssets } from "@/hooks/useAssets";
import { useFormTelemetry } from "@/hooks/useFormTelemetry";
import { ApiError } from "@/lib/api";
import { createAssetEntry } from "@/lib/inventory";
import { OFFICE_LABELS } from "@/lib/labels";
import {
  type FieldProblem,
  numberProblem,
  OFFICE_CURRENCY,
  trackEntryCreated,
  trackOrderFailed,
  trackOrderValidationFailed,
} from "@/lib/telemetry-inventory";

type Campo = "asset_id" | "quantity" | "unit_cost" | "supplier";

/**
 * Los mensajes de Pydantic llegan en inglés («Input should be greater than
 * 0»). Si la API rechaza un campo, se muestra el texto en español de ese
 * campo; cualquier otro error va al mensaje general con el texto de la API.
 */
const MENSAJE_API_POR_CAMPO: Record<Campo, string> = {
  asset_id: "La API ha rechazado el activo: elige uno de la lista.",
  quantity: "La API ha rechazado la cantidad: tiene que ser un número entero mayor que cero.",
  unit_cost: "La API ha rechazado el costo: tiene que ser mayor que cero y con dos decimales como mucho.",
  supplier: "La API ha rechazado el proveedor: no puede estar vacío ni pasar de 200 caracteres.",
};

/**
 * Registro de una entrada de activos (AssetEntry): una compra o entrega de
 * proveedor recibida. POST /inventory/orders/inbound.
 */
export default function AssetEntryForm() {
  const { assets, isLoading, error: errorActivos, recargar } = useAssets();

  // Si se llega desde la fila de un activo (?asset=3), viene ya elegido.
  const params = useSearchParams();
  const [assetId, setAssetId] = useState(params.get("asset") ?? "");
  const [cantidad, setCantidad] = useState("");
  const [costo, setCosto] = useState("");
  const [proveedor, setProveedor] = useState("");

  const [errores, setErrores] = useState<Partial<Record<Campo, string>>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [confirmacion, setConfirmacion] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const telemetria = useFormTelemetry("inbound_order_create");

  // Un ?asset= que no existe se queda sin elegir, en vez de enviar un id falso.
  const activo = assets.find((a) => String(a.id) === assetId);
  const valorSelector = activo ? assetId : "";

  function limpiarMensajes(campo: Campo) {
    // Al corregir un campo, su error desaparece.
    setErrores((anteriores) => {
      const copia = { ...anteriores };
      delete copia[campo];
      return copia;
    });
    setConfirmacion(null);
  }

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault();
    if (enviando) return;

    const unidades = parseQuantity(cantidad);
    const costoUnitario = parseUnitCost(costo);
    const erroresLocales: Partial<Record<Campo, string>> = {};
    if (!activo) erroresLocales.asset_id = "Elige el activo que se ha recibido.";
    if (unidades === null) erroresLocales.quantity = "Introduce un número entero de unidades, mayor que cero.";
    if (costoUnitario === null) {
      erroresLocales.unit_cost = "Introduce lo pagado por unidad: mayor que cero y con dos decimales como mucho.";
    }
    if (!proveedor.trim()) erroresLocales.supplier = "Indica el proveedor o vendedor.";

    setConfirmacion(null);
    if (!activo || unidades === null || costoUnitario === null || Object.keys(erroresLocales).length > 0) {
      setErrores(erroresLocales);
      setErrorGeneral("Revisa los campos marcados.");
      const problemas: FieldProblem[] = [];
      if (!activo) problemas.push({ field: "asset_id", code: "missing" });
      if (unidades === null) problemas.push(numberProblem("quantity", cantidad));
      if (costoUnitario === null) problemas.push(numberProblem("unit_cost", costo));
      if (!proveedor.trim()) problemas.push({ field: "supplier", code: "missing" });
      trackOrderValidationFailed("inbound", "client", activo, unidades, problemas);
      telemetria.failed();
      return;
    }

    setEnviando(true);
    setErrores({});
    setErrorGeneral(null);

    try {
      const entrada = await createAssetEntry({
        asset_id: activo.id,
        quantity: unidades,
        unit_cost: costoUnitario,
        supplier: proveedor.trim(),
        // La entrada se registra en la oficina del activo: la API rechaza otra.
        office: activo.office,
      });

      trackEntryCreated(activo, entrada);
      telemetria.completed();

      // Sin punto final: el proveedor suele acabar en «S.L.».
      setConfirmacion(
        `Entrada registrada: ${entrada.quantity} × ${entrada.asset_name} (${entrada.asset_sku}) ` +
          `en ${OFFICE_LABELS[entrada.office] ?? entrada.office} · Proveedor: ${entrada.supplier}`,
      );
      // Formulario limpio para la siguiente entrega, y el stock al día.
      setAssetId("");
      setCantidad("");
      setCosto("");
      setProveedor("");
      recargar();
    } catch (e) {
      telemetria.failed();
      if (!(e instanceof ApiError)) {
        setErrorGeneral("No se ha podido registrar la entrada. Inténtalo de nuevo.");
        return;
      }
      trackOrderFailed("inbound", activo, unidades, e);

      const erroresApi: Partial<Record<Campo, string>> = {};
      for (const campo of Object.keys(e.fieldErrors)) {
        if (campo in MENSAJE_API_POR_CAMPO) {
          erroresApi[campo as Campo] = MENSAJE_API_POR_CAMPO[campo as Campo];
        }
      }
      setErrores(erroresApi);
      // 400 (oficina), 404 (activo borrado) o 5xx: el mensaje de la API, tal cual.
      setErrorGeneral(
        Object.keys(erroresApi).length > 0
          ? "La API ha rechazado la entrada. Revisa los campos marcados."
          : e.message,
      );
    } finally {
      setEnviando(false);
    }
  }

  if (errorActivos) {
    return <AssetsLoadError texto={errorActivos} onRetry={recargar} />;
  }

  return (
    <form onSubmit={enviar} onChange={telemetria.onChange} noValidate className="space-y-5">
      <OrderConfirmation texto={confirmacion} />

      <div className="grid gap-5 rounded-lg border border-marca-800 bg-marca-900 p-5 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <AssetSelect
            assets={assets}
            value={valorSelector}
            disabled={isLoading}
            error={errores.asset_id}
            hintId="asset-hint"
            onChange={(valor) => {
              setAssetId(valor);
              limpiarMensajes("asset_id");
            }}
          />
          {activo && !errores.asset_id && (
            <p id="asset-hint" className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">
              Oficina receptora: <span className="text-slate-200">{OFFICE_LABELS[activo.office]}</span>
              <span aria-hidden="true">·</span>
              Stock actual: <StockBadge stock={activo.current_stock} inline />
            </p>
          )}
        </div>

        <div>
          <label htmlFor="quantity" className={LABEL_CLASS}>
            Unidades recibidas
            <Required />
          </label>
          <input
            id="quantity"
            type="number"
            inputMode="numeric"
            min="1"
            step="1"
            value={cantidad}
            placeholder="10"
            aria-invalid={Boolean(errores.quantity)}
            aria-describedby={errores.quantity ? "quantity-error" : undefined}
            onChange={(evento) => {
              setCantidad(evento.target.value);
              limpiarMensajes("quantity");
            }}
            className={INPUT_CLASS}
          />
          <FieldError id="quantity" texto={errores.quantity} />
        </div>

        <div>
          <label htmlFor="unit_cost" className={LABEL_CLASS}>
            Costo unitario{activo ? ` (${OFFICE_CURRENCY[activo.office]})` : ""}
            <Required />
          </label>
          <input
            id="unit_cost"
            type="text"
            inputMode="decimal"
            value={costo}
            placeholder="12,50"
            aria-invalid={Boolean(errores.unit_cost)}
            aria-describedby={errores.unit_cost ? "unit_cost-error" : "unit_cost-hint"}
            onChange={(evento) => {
              setCosto(evento.target.value);
              limpiarMensajes("unit_cost");
            }}
            className={INPUT_CLASS}
          />
          {errores.unit_cost ? (
            <FieldError id="unit_cost" texto={errores.unit_cost} />
          ) : (
            <p id="unit_cost-hint" className="mt-1 text-xs text-slate-400">
              Lo pagado por cada unidad, en la moneda de la oficina.
            </p>
          )}
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="supplier" className={LABEL_CLASS}>
            Proveedor
            <Required />
          </label>
          <input
            id="supplier"
            type="text"
            maxLength={200}
            value={proveedor}
            placeholder="TechDistrib Valencia S.L."
            aria-invalid={Boolean(errores.supplier)}
            aria-describedby={errores.supplier ? "supplier-error" : "supplier-hint"}
            onChange={(evento) => {
              setProveedor(evento.target.value);
              limpiarMensajes("supplier");
            }}
            className={INPUT_CLASS}
          />
          {errores.supplier ? (
            <FieldError id="supplier" texto={errores.supplier} />
          ) : (
            <p id="supplier-hint" className="mt-1 text-xs text-slate-400">
              Nombre del proveedor o vendedor que ha hecho la entrega.
            </p>
          )}
        </div>
      </div>

      <OrderError texto={errorGeneral} />

      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={enviando || isLoading}
          className="rounded-md bg-acento-500 px-4 py-2 text-sm font-semibold text-marca-950 transition-colors hover:bg-acento-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {enviando ? "Registrando…" : "Registrar entrada"}
        </button>
        <Link
          href="/inventory/products"
          className="rounded-md px-3 py-2 text-sm text-slate-300 underline underline-offset-4 hover:text-slate-100"
        >
          Cancelar
        </Link>
      </div>
    </form>
  );
}
