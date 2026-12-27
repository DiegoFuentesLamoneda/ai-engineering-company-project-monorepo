/**
 * Semanas del reporte: de lunes a domingo, cortadas en UTC como en el pipeline.
 * Una semana se nombra por su lunes, en formato "2026-12-14".
 */

const UN_DIA_MS = 24 * 60 * 60 * 1000;

function aIso(fecha: Date): string {
  return fecha.toISOString().slice(0, 10);
}

export function sumarDias(iso: string, dias: number): string {
  return aIso(new Date(Date.parse(iso) + dias * UN_DIA_MS));
}

/** El lunes de la semana de esa fecha, o undefined si el texto no es una fecha. */
export function lunesDe(texto: string | null): string | undefined {
  if (!texto || !/^\d{4}-\d{2}-\d{2}$/.test(texto)) return undefined;
  const fecha = new Date(texto);
  if (Number.isNaN(fecha.getTime())) return undefined;
  // getUTCDay() empieza en domingo: 0 pasa a ser 6 días después del lunes.
  return sumarDias(aIso(fecha), -((fecha.getUTCDay() + 6) % 7));
}

/** Los lunes de las últimas semanas terminadas, de la más reciente a la más antigua. */
export function ultimasSemanas(cuantas: number): string[] {
  const estaSemana = lunesDe(aIso(new Date())) as string;
  return Array.from({ length: cuantas }, (_, i) => sumarDias(estaSemana, -7 * (i + 1)));
}
