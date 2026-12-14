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
} from "@/components/InventoryFormParts";
import StockBadge from "@/components/StockBadge";
import { useAssetStock } from "@/hooks/useAssetStock";
import { useAssets } from "@/hooks/useAssets";
import { ApiError } from "@/lib/api";
import { createAssetExit, getAsset } from "@/lib/inventory";
import { EXIT_TYPE_DESCRIPTIONS, EXIT_TYPE_LABELS, EXIT_TYPE_VALUES, OFFICE_LABELS } from "@/lib/labels";
import type { ExitType } from "@/types/inventory";

type Campo = "asset_id" | "quantity" | "exit_type" | "assigned_to";

/** Los mensajes de Pydantic llegan en inglés: cada campo rechazado, en español. */
const MENSAJE_API_POR_CAMPO: Record<Campo, string> = {
  asset_id: "La API ha rechazado el activo: elige uno de la lista.",
  quantity: "La API ha rechazado la cantidad: tiene que ser un número entero mayor que cero.",
  exit_type: "La API ha rechazado el tipo de salida: elige asignación o consumo.",
  assigned_to: "La API ha rechazado el empleado: no puede estar vacío ni pasar de 200 caracteres.",
};

/**
 * Registro de una salida de activos (AssetExit): una asignación a un empleado
 * o un consumo. POST /inventory/orders/outbound.
 *
 * Tres cosas que pide el enunciado y dónde están:
 * 1. El stock del activo elegido se pide a la API al cambiar la selección
 *    (useAssetStock) y se ve antes de escribir la cantidad.
 * 2. Si la cantidad supera ese stock, se avisa antes de enviar. El aviso no
 *    bloquea el botón: el stock puede haber cambiado, y quien decide es la API.
 * 3. Su 400 por falta de stock sale junto al campo de cantidad, con el
 *    mensaje de la API, y el stock mostrado se actualiza.
 */
export default function AssetExitForm() {
  const { assets, isLoading: cargandoActivos, error: errorActivos, recargar } = useAssets();

  const params = useSearchParams();
  const [assetId, setAssetId] = useState(params.get("asset") ?? "");
  const [cantidad, setCantidad] = useState("");
  const [tipo, setTipo] = useState<ExitType | "">("");
  const [empleado, setEmpleado] = useState("");

  const [errores, setErrores] = useState<Partial<Record<Campo, string>>>({});
  /** El 400 de la API: va junto a la cantidad, no arriba del todo. */
  const [errorStockApi, setErrorStockApi] = useState<string | null>(null);
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [confirmacion, setConfirmacion] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  // Un ?asset= que no está en la lista se queda sin elegir.
  const elegido = assets.find((a) => String(a.id) === assetId);
  const stock = useAssetStock(elegido ? elegido.id : null);

  const unidades = parseQuantity(cantidad);
  const disponible = stock.asset?.current_stock ?? null;
  const superaStock = unidades !== null && disponible !== null && unidades > disponible;

  function limpiarMensajes(campo: Campo) {
    setErrores((anteriores) => {
      const copia = { ...anteriores };
      delete copia[campo];
      return copia;
    });
    if (campo === "quantity" || campo === "asset_id") setErrorStockApi(null);
    setConfirmacion(null);
  }

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault();
    if (enviando) return;

    const erroresLocales: Partial<Record<Campo, string>> = {};
    if (!elegido) erroresLocales.asset_id = "Elige el activo que sale.";
    if (unidades === null) erroresLocales.quantity = "Introduce un número entero de unidades, mayor que cero.";
    if (!tipo) erroresLocales.exit_type = "Indica si es una asignación o un consumo.";
    if (tipo === "allocation" && !empleado.trim()) {
      erroresLocales.assigned_to = "Indica a qué empleado se asigna (nombre o ID).";
    }

    setConfirmacion(null);
    setErrorStockApi(null);
    if (!elegido || unidades === null || !tipo || Object.keys(erroresLocales).length > 0) {
      setErrores(erroresLocales);
      setErrorGeneral("Revisa los campos marcados.");
      return;
    }

    setEnviando(true);
    setErrores({});
    setErrorGeneral(null);

    try {
      const salida = await createAssetExit({
        asset_id: elegido.id,
        quantity: unidades,
        exit_type: tipo,
        // Regla 3 del ticket: nombre en una asignación, null en un consumo.
        assigned_to: tipo === "allocation" ? empleado.trim() : null,
        office: elegido.office,
      });

      // El stock que queda, leído de la API. Si esa lectura falla, la salida
      // ya está guardada: se confirma igual, sin la cifra.
      let quedan = "";
      try {
        const actualizado = await getAsset(salida.asset_id);
        quedan = ` · Quedan ${actualizado.current_stock} unidades`;
      } catch {
        // Sin cifra.
      }

      const destino =
        salida.exit_type === "allocation"
          ? `asignación a ${salida.assigned_to}`
          : EXIT_TYPE_LABELS.consumption.toLowerCase();
      setConfirmacion(
        `Salida registrada: ${salida.quantity} × ${salida.asset.name} (${salida.asset.sku}), ${destino}${quedan}`,
      );
      setAssetId("");
      setCantidad("");
      setTipo("");
      setEmpleado("");
      recargar();
    } catch (e) {
      if (!(e instanceof ApiError)) {
        setErrorGeneral("No se ha podido registrar la salida. Inténtalo de nuevo.");
        return;
      }

      if (e.status === 400) {
        // Stock insuficiente: «Insufficient stock for asset '…'. Available: …,
        // requested: ….» (literal del ticket). Junto a la cantidad, y con el
        // stock al día para que se vea cuánto hay de verdad.
        setErrorStockApi(e.message);
        stock.recargar();
        recargar();
        return;
      }

      const erroresApi: Partial<Record<Campo, string>> = {};
      for (const campo of Object.keys(e.fieldErrors)) {
        if (campo in MENSAJE_API_POR_CAMPO) {
          erroresApi[campo as Campo] = MENSAJE_API_POR_CAMPO[campo as Campo];
        }
      }
      setErrores(erroresApi);
      setErrorGeneral(
        Object.keys(erroresApi).length > 0
          ? "La API ha rechazado la salida. Revisa los campos marcados."
          : e.message,
      );
    } finally {
      setEnviando(false);
    }
  }

  if (errorActivos) {
    return <AssetsLoadError texto={errorActivos} onRetry={recargar} />;
  }

  // Lo que describe el campo de cantidad: el error, el 400 y el aviso, en ese orden.
  const descripcionCantidad =
    [
      errores.quantity && "quantity-error",
      errorStockApi && "quantity-api-error",
      superaStock && !errorStockApi && "quantity-warning",
    ]
      .filter(Boolean)
      .join(" ") || undefined;

  return (
    <form onSubmit={enviar} noValidate className="space-y-5">
      <OrderConfirmation texto={confirmacion} />

      <div className="grid gap-5 rounded-lg border border-marca-800 bg-marca-900 p-5 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <AssetSelect
            assets={assets}
            value={elegido ? assetId : ""}
            disabled={cargandoActivos}
            error={errores.asset_id}
            hintId="stock-panel"
            onChange={(valor) => {
              setAssetId(valor);
              limpiarMensajes("asset_id");
            }}
          />

          {/* El stock del activo elegido, recién pedido a la API. */}
          {elegido && (
            <div
              id="stock-panel"
              aria-live="polite"
              className="mt-3 rounded-md border border-marca-700 bg-marca-950 px-3 py-2 text-sm"
            >
              {stock.isLoading && !stock.asset && (
                <p className="text-slate-400">Consultando el stock…</p>
              )}
              {stock.error && (
                <p className="text-red-200">
                  No se ha podido consultar el stock: {stock.error}{" "}
                  <button
                    type="button"
                    onClick={stock.recargar}
                    className="underline underline-offset-4 hover:text-white"
                  >
                    Reintentar
                  </button>
                </p>
              )}
              {stock.asset && (
                <p className="flex flex-wrap items-center gap-2 text-slate-300">
                  Stock disponible: <StockBadge stock={stock.asset.current_stock} inline />
                  <span aria-hidden="true">·</span>
                  Oficina: <span className="text-slate-100">{OFFICE_LABELS[stock.asset.office]}</span>
                </p>
              )}
            </div>
          )}
        </div>

        <fieldset className="sm:col-span-2" aria-describedby={errores.exit_type ? "exit_type-error" : undefined}>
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
                  checked={tipo === valor}
                  onChange={() => {
                    setTipo(valor);
                    limpiarMensajes("exit_type");
                    limpiarMensajes("assigned_to");
                  }}
                  className="mt-0.5 accent-acento-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
                />
                <span>
                  <span className="block font-medium">{EXIT_TYPE_LABELS[valor]}</span>
                  <span className="block text-xs text-slate-400">{EXIT_TYPE_DESCRIPTIONS[valor]}</span>
                </span>
              </label>
            ))}
          </div>
          <FieldError id="exit_type" texto={errores.exit_type} />
        </fieldset>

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
            value={cantidad}
            placeholder="1"
            aria-invalid={Boolean(errores.quantity || errorStockApi)}
            aria-describedby={descripcionCantidad}
            onChange={(evento) => {
              setCantidad(evento.target.value);
              limpiarMensajes("quantity");
            }}
            className={INPUT_CLASS}
          />
          <FieldError id="quantity" texto={errores.quantity} />

          {/* Salvaguarda de UX: avisa, pero la regla de verdad la aplica la API. */}
          {superaStock && !errorStockApi && (
            <p
              id="quantity-warning"
              className="mt-1 rounded border border-amber-700 bg-amber-950 px-2 py-1 text-xs text-amber-100"
            >
              ⚠ Pides {unidades} y hay {disponible} disponibles. La API rechazará esta salida.
            </p>
          )}

          {/* El 400 de la API, junto al campo que lo provoca. */}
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

        {tipo === "allocation" && (
          <div>
            <label htmlFor="assigned_to" className={LABEL_CLASS}>
              Asignado a
              <Required />
            </label>
            <input
              id="assigned_to"
              type="text"
              maxLength={200}
              value={empleado}
              placeholder="Lucía Ferrer"
              aria-invalid={Boolean(errores.assigned_to)}
              aria-describedby={errores.assigned_to ? "assigned_to-error" : "assigned_to-hint"}
              onChange={(evento) => {
                setEmpleado(evento.target.value);
                limpiarMensajes("assigned_to");
              }}
              className={INPUT_CLASS}
            />
            {errores.assigned_to ? (
              <FieldError id="assigned_to" texto={errores.assigned_to} />
            ) : (
              <p id="assigned_to-hint" className="mt-1 text-xs text-slate-500">
                Nombre o ID del empleado que recibe el activo.
              </p>
            )}
          </div>
        )}
      </div>

      <OrderError texto={errorGeneral} />

      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={enviando || cargandoActivos}
          className="rounded-md bg-acento-500 px-4 py-2 text-sm font-semibold text-marca-950 transition-colors hover:bg-acento-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {enviando ? "Registrando…" : "Registrar salida"}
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
