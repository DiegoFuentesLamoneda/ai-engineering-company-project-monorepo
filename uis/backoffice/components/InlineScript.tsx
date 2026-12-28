/**
 * Un script que se ejecuta mientras el navegador lee el HTML, antes de pintar
 * y sin esperar a React. Es el patrón de la guía de Next "Preventing flash
 * before hydration".
 *
 * Solo sirve al cargar la página. Al navegar por dentro de la aplicación el
 * navegador no ejecuta los scripts que inserta React, y por eso ahí se marca
 * como texto: así React tampoco avisa en desarrollo.
 */
export default function InlineScript({ code }: { code: string }) {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: code }}
    />
  );
}
