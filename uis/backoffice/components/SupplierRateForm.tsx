"use client";

import { useState } from "react";
import { ApiError, updateSupplierRate } from "@/lib/api";
import type { SupplierListItem } from "@/types/supplier";

const CLASE_BOTON =
  "rounded-md px-2 py-1 text-xs font-medium focus-visible:outline-2 focus-visible:outline-offset-2 " +
  "focus-visible:outline-acento-400 disabled:cursor-not-allowed disabled:opacity-40";

interface Props {
  supplier: SupplierListItem;
  onActualizado: (supplier: SupplierListItem) => void;
  /** Se ha guardado o se ha cancelado: la fila vuelve a solo lectura. */
  onCerrar: () => void;
}

/**
 * El formulario para cambiar la tarifa de una fila. SupplierRateEditor lo
 * descarga al pulsar «Cambiar»: importarlo solo desde allí, con lazy().
 */
export default function SupplierRateForm({ supplier, onActualizado, onCerrar }: Props) {
  const [valor, setValor] = useState(String(supplier.monthly_rate));
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const idInput = `tarifa-${supplier.id}`;

  async function guardar(evento: React.FormEvent) {
    evento.preventDefault();
    if (guardando) return;

    // Misma regla que la API (> 0), comprobada antes de enviar.
    const tarifa = Number(valor.replace(",", "."));
    if (valor.trim() === "" || !Number.isFinite(tarifa) || tarifa <= 0) {
      setError("Introduce un importe mayor que cero.");
      return;
    }

    setGuardando(true);
    setError(null);
    try {
      onActualizado(await updateSupplierRate(supplier.id, tarifa));
      onCerrar();
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 422
          ? "La API ha rechazado el importe: tiene que ser mayor que cero."
          : e instanceof ApiError
            ? e.message
            : "No se ha podido guardar la tarifa.",
      );
    } finally {
      setGuardando(false);
    }
  }

  return (
    <form onSubmit={guardar} noValidate className="min-w-48">
      <label htmlFor={idInput} className="sr-only">
        Nueva tarifa mensual de {supplier.name} en {supplier.currency}
      </label>
      <div className="flex items-center gap-1.5">
        <input
          id={idInput}
          type="number"
          inputMode="decimal"
          min="0.01"
          step="0.01"
          value={valor}
          autoFocus
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${idInput}-error` : undefined}
          onChange={(evento) => setValor(evento.target.value)}
          onKeyDown={(evento) => {
            if (evento.key === "Escape") onCerrar();
          }}
          className="w-24 rounded-md border border-marca-700 bg-marca-950 px-2 py-1 text-sm text-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-acento-400"
        />
        <span className="text-xs text-slate-400">{supplier.currency}</span>
        <button
          type="submit"
          disabled={guardando}
          className={`${CLASE_BOTON} bg-acento-500 text-marca-950 hover:bg-acento-400`}
        >
          {guardando ? "…" : "Guardar"}
        </button>
        <button
          type="button"
          onClick={onCerrar}
          className={`${CLASE_BOTON} text-slate-300 hover:text-white`}
        >
          Cancelar
        </button>
      </div>
      {error && (
        <p id={`${idInput}-error`} role="alert" className="mt-1 text-xs text-red-300">
          {error}
        </p>
      )}
    </form>
  );
}
