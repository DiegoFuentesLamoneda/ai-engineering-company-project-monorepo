import { LOW_STOCK_MAX, stockLevel } from "@/lib/inventory";
import { STOCK_LEVEL_BADGE_STYLES, STOCK_LEVEL_LABELS } from "@/lib/labels";

/**
 * El stock de un activo con su color. El color nunca va solo: lleva también
 * el texto («Stock bajo»), para quien no distingue el rojo del verde.
 */
export default function StockBadge({ stock, inline = false }: { stock: number; inline?: boolean }) {
  const nivel = stockLevel(stock);

  return (
    <span className="inline-flex items-center gap-2">
      {/* En la tabla, ancho fijo para que las cifras queden alineadas; en un texto, el justo. */}
      <span className={`font-semibold tabular-nums text-white ${inline ? "" : "w-8 text-right"}`}>
        {stock}
      </span>
      <span
        className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STOCK_LEVEL_BADGE_STYLES[nivel]}`}
      >
        {STOCK_LEVEL_LABELS[nivel]}
      </span>
    </span>
  );
}

/** La leyenda de los umbrales, para que el color no haya que adivinarlo. */
export function StockLegend() {
  return (
    <p className="text-xs text-slate-400">
      <span className="font-medium text-slate-300">Código de color:</span>{" "}
      {STOCK_LEVEL_LABELS.out} con 0 unidades · {STOCK_LEVEL_LABELS.low} de 1 a {LOW_STOCK_MAX} ·{" "}
      {STOCK_LEVEL_LABELS.ok} con {LOW_STOCK_MAX + 1} o más
    </p>
  );
}
