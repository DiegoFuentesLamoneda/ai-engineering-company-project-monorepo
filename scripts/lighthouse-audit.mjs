/**
 * Mide los dos frontends con Lighthouse y guarda puntuaciones y capturas.
 *
 *   node scripts/lighthouse-audit.mjs <carpeta de salida> [filtro]
 *
 * `filtro` limita las páginas por nombre (p. ej. "website" o "backoffice-panel").
 *
 * Los servidores tienen que estar ya arrancados y en modo producción (web en
 * :3000, backoffice en :3001). Lighthouse no es dependencia del monorepo: se
 * instala en una carpeta aparte y se indica con LH_DIR. Ver audit/README.md.
 *
 * Cada página se mide RUNS veces (3 por defecto) y se guarda la ejecución de
 * Performance mediana: una sola medición varía demasiado para comparar.
 *
 * Variables: LH_DIR, CHROME_PATH, RUNS, AUDIT_EMAIL y AUDIT_PASSWORD (cuenta
 * de prueba con la que se entra en las vistas protegidas del backoffice).
 */

import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [salida, filtro = ""] = process.argv.slice(2);
if (!salida || !process.env.LH_DIR || !process.env.CHROME_PATH) {
  console.error("Uso: LH_DIR=… CHROME_PATH=… node scripts/lighthouse-audit.mjs <salida> [filtro]");
  process.exit(1);
}

const require = createRequire(path.join(path.resolve(process.env.LH_DIR), "package.json"));
const importar = (modulo) => import(pathToFileURL(require.resolve(modulo)).href);
const { default: lighthouse, desktopConfig, generateReport } = await importar("lighthouse");
const { default: puppeteer } = await importar("puppeteer-core");

const WEB = process.env.WEB_URL ?? "http://localhost:3000";
const BACKOFFICE = process.env.BACKOFFICE_URL ?? "http://localhost:3001";
const RUNS = Number(process.env.RUNS ?? 3);
const CATEGORIAS = ["performance", "accessibility", "best-practices", "seo"];

const PAGINAS = [
  { nombre: "website-home", url: `${WEB}/` },
  { nombre: "website-application", url: `${WEB}/application.html` },
  { nombre: "backoffice-login", url: `${BACKOFFICE}/login` },
  { nombre: "backoffice-panel", url: `${BACKOFFICE}/`, sesion: true },
  { nombre: "backoffice-incidents", url: `${BACKOFFICE}/incidents`, sesion: true },
].filter((pagina) => pagina.nombre.includes(filtro));

async function iniciarSesion() {
  const respuesta = await fetch(`${BACKOFFICE}/nexova-api/auth/login`, {
    method: "POST",
    body: new URLSearchParams({
      username: process.env.AUDIT_EMAIL ?? "",
      password: process.env.AUDIT_PASSWORD ?? "",
    }),
  });
  if (!respuesta.ok) throw new Error(`No se pudo iniciar sesión: ${respuesta.status}`);
  return (await respuesta.json()).access_token;
}

/** Una vista que no llega a la API pinta un error y mide mejor: no vale. */
function comprobarDatos(lhr) {
  const peticiones = lhr.audits["network-requests"].details.items.filter((p) =>
    p.url.includes("/nexova-api/"),
  );
  const fallidas = peticiones.filter((p) => p.statusCode !== 200 || !p.url.startsWith("http"));
  if (!peticiones.length || fallidas.length) {
    throw new Error(`La vista no recibió sus datos: ${fallidas.map((p) => p.url).join(", ")}`);
  }
}

/** Un navegador nuevo por medición: caché vacía y, si hace falta, con sesión. */
async function medir(pagina, modo, token) {
  const navegador = await puppeteer.launch({ executablePath: process.env.CHROME_PATH });
  try {
    const page = await navegador.newPage();
    if (pagina.sesion) {
      // La sesión vive en localStorage, que es por origen. Se abre el favicon,
      // y no una página, para no dejar los chunks de la aplicación en caché.
      await page.goto(`${BACKOFFICE}/favicon.ico`);
      await page.evaluate((t) => localStorage.setItem("nexova.backoffice.token", t), token);
    }
    const opciones = { onlyCategories: CATEGORIAS, disableStorageReset: Boolean(pagina.sesion) };
    const { lhr } = await lighthouse(
      pagina.url,
      opciones,
      modo === "desktop" ? desktopConfig : undefined,
      page,
    );
    if (lhr.runtimeError) throw new Error(lhr.runtimeError.message);
    if (new URL(lhr.finalDisplayedUrl).pathname !== new URL(pagina.url).pathname) {
      throw new Error(`Se midió ${lhr.finalDisplayedUrl} en vez de ${pagina.url}`);
    }
    if (pagina.sesion) comprobarDatos(lhr);
    return lhr;
  } finally {
    await navegador.close();
  }
}

/** Captura del informe HTML de Lighthouse: puntuaciones, métricas y hallazgos. */
async function capturar(lhr, destino) {
  const navegador = await puppeteer.launch({ executablePath: process.env.CHROME_PATH });
  try {
    const page = await navegador.newPage();
    await page.setViewport({ width: 1100, height: 1500 });
    await page.setContent(generateReport(lhr, "html"), { waitUntil: "load" });
    // Con cuatro 100, el informe lanza confeti encima de las puntuaciones.
    await page.addStyleTag({ content: ".lh-pyro, .lh-pyro * { display: none !important }" });
    await new Promise((listo) => setTimeout(listo, 1000));
    await page.screenshot({ path: destino });
  } finally {
    await navegador.close();
  }
}

const valor = (lhr, id) => lhr.audits[id]?.numericValue ?? 0;

function resumir(pagina, modo, ejecuciones, mediana) {
  return {
    page: pagina.nombre,
    mode: modo,
    ...Object.fromEntries(
      CATEGORIAS.map((id) => [id, Math.round(mediana.categories[id].score * 100)]),
    ),
    performanceRuns: ejecuciones.map((lhr) => Math.round(lhr.categories.performance.score * 100)),
    ttfbMs: Math.round(valor(mediana, "server-response-time")),
    fcpMs: Math.round(valor(mediana, "first-contentful-paint")),
    lcpMs: Math.round(valor(mediana, "largest-contentful-paint")),
    tbtMs: Math.round(valor(mediana, "total-blocking-time")),
    cls: Number(valor(mediana, "cumulative-layout-shift").toFixed(3)),
    transferKb: Math.round(valor(mediana, "total-byte-weight") / 1024),
    // Lo que no llega al 100 %: la lista de la que parte el análisis.
    failing: Object.values(mediana.audits)
      .filter((a) => a.score !== null && a.score < 0.9)
      .map((a) => a.id),
  };
}

await mkdir(salida, { recursive: true });
const ficheroResumen = path.join(salida, "scores.json");
const previo = await readFile(ficheroResumen, "utf8").then(JSON.parse, () => []);
const resumen = new Map(previo.map((fila) => [`${fila.page}-${fila.mode}`, fila]));

const token = PAGINAS.some((p) => p.sesion) ? await iniciarSesion() : null;
for (const pagina of PAGINAS) {
  for (const modo of ["mobile", "desktop"]) {
    const ejecuciones = [];
    for (let i = 0; i < RUNS; i++) ejecuciones.push(await medir(pagina, modo, token));
    const orden = [...ejecuciones].sort(
      (a, b) =>
        a.categories.performance.score - b.categories.performance.score ||
        valor(b, "largest-contentful-paint") - valor(a, "largest-contentful-paint"),
    );
    const mediana = orden[Math.floor(orden.length / 2)];
    const clave = `${pagina.nombre}-${modo}`;
    await capturar(mediana, path.join(salida, `${clave}.png`));
    if (process.env.LHR_DIR) {
      await mkdir(process.env.LHR_DIR, { recursive: true });
      await writeFile(path.join(process.env.LHR_DIR, `${clave}.json`), JSON.stringify(mediana));
    }
    const fila = resumir(pagina, modo, ejecuciones, mediana);
    resumen.set(clave, fila);
    console.log(JSON.stringify(fila));
  }
}
await writeFile(ficheroResumen, `${JSON.stringify([...resumen.values()], null, 2)}\n`);
