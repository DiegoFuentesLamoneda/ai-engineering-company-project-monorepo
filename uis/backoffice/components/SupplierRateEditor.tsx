"use client";

import { lazy, Suspense, useState } from "react";
import { formatearFechaHora, formatearMoneda } from "@/lib/format";
import type { SupplierListItem } from "@/types/supplier";

const cargarFormulario = () => import("@/components/SupplierRateForm");

// Se descarga al ir a cambiar una tarifa: casi siempre el directorio se abre
// solo para consultar. Con lazy y no con next/dynamic, que pesa más que este
// formulario: ver CACHING_REPORT.md.
const SupplierRateForm = lazy(cargarFormulario);

/** Con el ratón encima o el foco en «Cambiar», para que al pulsar ya esté. */
function precargar() {
  // Si falla no pasa nada: se vuelve a pedir al pulsar.
  cargarFormulario().catch(() => {});
}

interface Props {
  supplier: SupplierListItem;
  onActualizado: (supplier: SupplierListItem) => void;
}

/**
 * Tarifa mensual de una fila: se lee y, con "Cambiar", se edita en el sitio.
 * Debajo, la fecha del ultimo cambio: es el dato con el que Patricia
 * justifica las variaciones de presupuesto.
 */
export default function SupplierRateEditor({ supplier, onActualizado }: Props) {
  const [editando, setEditando] = useState(false);

  if (editando) {
    return (
      <Suspense
        fallback={
          <span role="status" className="text-xs text-slate-400">
            Abriendo…
          </span>
        }
      >
        <SupplierRateForm
          supplier={supplier}
          onActualizado={onActualizado}
          onCerrar={() => setEditando(false)}
        />
      </Suspense>
    );
  }

  return (
    <div>
      <div className="flex items-center gap-2">
        <span className="font-medium tabular-nums text-slate-100">
          {formatearMoneda(supplier.monthly_rate, supplier.currency)}
        </span>
        <button
          type="button"
          onClick={() => setEditando(true)}
          onPointerEnter={precargar}
          onFocus={precargar}
          aria-label={`Cambiar la tarifa de ${supplier.name}`}
          className="rounded-md px-2 py-1 text-xs font-medium text-acento-400 underline underline-offset-4 hover:text-acento-300 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
        >
          Cambiar
        </button>
      </div>
      <span className="block text-xs text-slate-400">
        Desde el {formatearFechaHora(supplier.updated_at)}
      </span>
    </div>
  );
}
