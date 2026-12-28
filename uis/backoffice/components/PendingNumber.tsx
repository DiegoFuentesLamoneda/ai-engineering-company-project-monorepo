/**
 * Ocupa el sitio de una cifra que todavía se está pidiendo. Es texto normal,
 * así que hereda el tamaño del número y la página no se mueve cuando llega.
 * Quien lo usa avisa de la carga con un role="status".
 */
export default function PendingNumber() {
  return <span aria-hidden="true">–</span>;
}
