import { LOW_STOCK_MAX, stockLevel } from "@/lib/inventory";
import { STOCK_LEVEL_BADGE_STYLES, STOCK_LEVEL_LABELS } from "@/lib/labels";

/**
 * El stock de un activo con su color. El color nunca va solo: lleva también
 * el texto («Stock bajo»), para quien no distingue el rojo del verde.
 */
export default function StockBadge({ stock }: { stock: number }) {
  const nivel = stockLevel(stock);

  return (
    <span className="inline-flex items-center gap-2">
      <span className="w-8 text-right font-semibold tabular-nums text-white">{stock}</span>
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
