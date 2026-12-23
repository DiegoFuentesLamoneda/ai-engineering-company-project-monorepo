/**
 * El valor de la URL si es uno de los permitidos; si no, ningún filtro.
 * La URL la puede editar cualquiera, así que nunca se usa el valor crudo.
 */
export function valorPermitido<T extends string>(
  crudo: string | null,
  permitidos: readonly T[],
): T | undefined {
  return permitidos.includes(crudo as T) ? (crudo as T) : undefined;
}
