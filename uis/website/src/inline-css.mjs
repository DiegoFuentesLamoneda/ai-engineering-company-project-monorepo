/**
 * Incrusta styles.css dentro de las páginas, para publicarlas.
 *
 *   node src/inline-css.mjs <carpeta del sitio>
 *
 * Enlazada, la hoja de estilos retrasa el primer pintado: el navegador no la
 * pide hasta leer el HTML y no pinta nada hasta tenerla. Dentro del HTML llega
 * en la misma respuesta.
 *
 * Reescribe las páginas de la carpeta que recibe, así que se ejecuta sobre la
 * copia que se publica (la imagen de producción), nunca sobre el código: ahí
 * se conserva el <link>, que es lo que se edita y lo que usa `npm run dev`.
 */

import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const PAGINAS = ["index.html", "application.html"];
const ENLACE = '<link rel="stylesheet" href="styles.css">';

const carpeta = process.argv[2];
if (!carpeta) {
  console.error("Uso: node src/inline-css.mjs <carpeta del sitio>");
  process.exit(1);
}

const css = readFileSync(path.join(carpeta, "styles.css"), "utf8").trim();

for (const pagina of PAGINAS) {
  const ruta = path.join(carpeta, pagina);
  const html = readFileSync(ruta, "utf8");
  // Mejor que falle la construcción a publicar una página sin estilos.
  if (!html.includes(ENLACE)) {
    console.error(`${pagina}: no se encuentra ${ENLACE}`);
    process.exit(1);
  }
  // Con una función, los "$" del CSS no se interpretan como patrones.
  writeFileSync(ruta, html.replace(ENLACE, () => `<style>${css}</style>`));
  console.log(`${pagina}: CSS incrustado`);
}
