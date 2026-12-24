"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { parseQuantity } from "@/components/InventoryFormParts";
import { useAssetStock } from "@/hooks/useAssetStock";
import { useAssets } from "@/hooks/useAssets";
import { useFormTelemetry } from "@/hooks/useFormTelemetry";
import { ApiError } from "@/lib/api";
import { createAssetExit, getAsset } from "@/lib/inventory";
import { EXIT_TYPE_LABELS } from "@/lib/labels";
import {
  type FieldProblem,
  numberProblem,
  trackExitCreated,
  trackOrderFailed,
  trackOrderValidationFailed,
} from "@/lib/telemetry-inventory";
import type { ExitType } from "@/types/inventory";

export type CampoSalida = "asset_id" | "quantity" | "exit_type" | "assigned_to";
export type ErroresSalida = Partial<Record<CampoSalida, string>>;

/** Los mensajes de Pydantic llegan en inglés: cada campo rechazado, en español. */
const MENSAJE_API_POR_CAMPO: Record<CampoSalida, string> = {
  asset_id: "La API ha rechazado el activo: elige uno de la lista.",
  quantity: "La API ha rechazado la cantidad: tiene que ser un número entero mayor que cero.",
  exit_type: "La API ha rechazado el tipo de salida: elige asignación o consumo.",
  assigned_to: "La API ha rechazado el empleado: no puede estar vacío ni pasar de 200 caracteres.",
};

/**
 * Toda la lógica del formulario de salida, sin una sola etiqueta HTML:
 * valores, validación, envío a POST /inventory/orders/outbound y qué hacer
 * con cada respuesta. AssetExitForm solo pinta lo que devuelve.
 *
 * Separarlo así permite leer las reglas de negocio de un vistazo (qué se
 * valida, cuándo se avisa, qué pasa con un 400) sin pasar por 200 líneas de
 * clases de Tailwind.
 */
export function useAssetExitForm() {
  const { assets, isLoading: cargandoActivos, error: errorActivos, recargar } = useAssets();

  const params = useSearchParams();
  const [assetId, setAssetId] = useState(params.get("asset") ?? "");
  const [cantidad, setCantidad] = useState("");
  const [tipo, setTipo] = useState<ExitType | "">("");
  const [empleado, setEmpleado] = useState("");

  const [errores, setErrores] = useState<ErroresSalida>({});
  /** El 400 de la API: va junto a la cantidad, no arriba del todo. */
  const [errorStockApi, setErrorStockApi] = useState<string | null>(null);
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [confirmacion, setConfirmacion] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const telemetria = useFormTelemetry("outbound_order_create");

  // Un ?asset= que no está en la lista se queda sin elegir.
  const elegido = assets.find((a) => String(a.id) === assetId);
  const stock = useAssetStock(elegido ? elegido.id : null);

  const unidades = parseQuantity(cantidad);
  const disponible = stock.asset?.current_stock ?? null;
  // Salvaguarda de UX: avisa, pero no bloquea. La regla de verdad la aplica la API.
  const superaStock = unidades !== null && disponible !== null && unidades > disponible;

  function limpiarMensajes(...campos: CampoSalida[]) {
    setErrores((anteriores) => {
      const copia = { ...anteriores };
      for (const campo of campos) delete copia[campo];
      return copia;
    });
    if (campos.includes("quantity") || campos.includes("asset_id")) setErrorStockApi(null);
    setConfirmacion(null);
  }

  function cambiarActivo(valor: string) {
    setAssetId(valor);
    limpiarMensajes("asset_id");
  }

  function cambiarCantidad(valor: string) {
    setCantidad(valor);
    limpiarMensajes("quantity");
  }

  function cambiarTipo(valor: ExitType) {
    setTipo(valor);
    limpiarMensajes("exit_type", "assigned_to");
  }

  function cambiarEmpleado(valor: string) {
    setEmpleado(valor);
    limpiarMensajes("assigned_to");
  }

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault();
    if (enviando) return;

    const erroresLocales: ErroresSalida = {};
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
      const problemas: FieldProblem[] = [];
      if (!elegido) problemas.push({ field: "asset_id", code: "missing" });
      if (unidades === null) problemas.push(numberProblem("quantity", cantidad));
      if (!tipo) problemas.push({ field: "exit_type", code: "missing" });
      if (erroresLocales.assigned_to) problemas.push({ field: "assigned_to", code: "missing" });
      trackOrderValidationFailed("outbound", "client", elegido, unidades, problemas);
      telemetria.failed();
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

      trackExitCreated(elegido, salida);
      telemetria.completed();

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
        `Salida registrada: ${salida.quantity} × ${salida.asset_name} (${salida.asset_sku}), ${destino}${quedan}`,
      );
      setAssetId("");
      setCantidad("");
      setTipo("");
      setEmpleado("");
      recargar();
    } catch (e) {
      telemetria.failed();
      if (!(e instanceof ApiError)) {
        setErrorGeneral("No se ha podido registrar la salida. Inténtalo de nuevo.");
        return;
      }
      trackOrderFailed("outbound", elegido, unidades, e);

      if (e.status === 400) {
        // Stock insuficiente: «Insufficient stock for asset '…'. Available: …,
        // requested: ….» (literal del ticket). Junto a la cantidad, y con el
        // stock al día para que se vea cuánto hay de verdad.
        setErrorStockApi(e.message);
        stock.recargar();
        recargar();
        return;
      }

      const erroresApi: ErroresSalida = {};
      for (const campo of Object.keys(e.fieldErrors)) {
        if (campo in MENSAJE_API_POR_CAMPO) {
          erroresApi[campo as CampoSalida] = MENSAJE_API_POR_CAMPO[campo as CampoSalida];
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

  return {
    assets,
    cargandoActivos,
    errorActivos,
    recargarActivos: recargar,
    /** "" si el ?asset= o la selección no están en la lista. */
    assetId: elegido ? assetId : "",
    elegido,
    stock,
    cantidad,
    unidades,
    disponible,
    superaStock,
    tipo,
    empleado,
    errores,
    errorStockApi,
    errorGeneral,
    confirmacion,
    enviando,
    cambiarActivo,
    cambiarCantidad,
    cambiarTipo,
    cambiarEmpleado,
    enviar,
    /** Para el onChange del <form>: apunta que se ha empezado a rellenar. */
    alCambiar: telemetria.onChange,
  };
}
