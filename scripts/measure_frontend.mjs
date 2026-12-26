/**
 * Mide el JavaScript que descarga el backoffice y lo que tarda React en pintar.
 *
 *   node scripts/measure_frontend.mjs
 *
 * Necesita el backoffice compilado con `next build --profile` y la API de
 * volumen con datos inventados: los pasos, en scripts/README.es.md.
 *
 * - **JavaScript:** KB comprimidos, como la pestaña Network. Cada pantalla se
 *   abre con la caché vacía. Después se hace la acción que necesita el
 *   componente diferido, y se apunta lo que se descarga en ese momento.
 * - **React:** el `actualDuration` de cada render, el mismo número que enseña
 *   el Profiler de React DevTools. Se da la pasada mediana de cada acción.
 *
 * Variables: LH_DIR (carpeta con puppeteer-core instalado), CHROME_PATH,
 * BACKOFFICE_URL, AUDIT_EMAIL y AUDIT_PASSWORD.
 */

import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

if (!process.env.LH_DIR || !process.env.CHROME_PATH) {
  console.error("Uso: LH_DIR=… CHROME_PATH=… node scripts/measure_frontend.mjs");
  process.exit(1);
}
const require = createRequire(path.join(path.resolve(process.env.LH_DIR), "package.json"));
const modulo = await import(pathToFileURL(require.resolve("puppeteer-core")).href);
const puppeteer = modulo.default ?? modulo;

const BACKOFFICE = process.env.BACKOFFICE_URL ?? "http://localhost:3011";
// La cuenta de prueba que crea seed_performance.py.
const EMAIL = process.env.AUDIT_EMAIL ?? "medicion@nexova.test";
const PASSWORD = process.env.AUDIT_PASSWORD ?? "medicion-local-2026";
const CSV = fileURLToPath(new URL("./incidents-nexova.csv", import.meta.url));
const PASADAS = 5;

const PANTALLAS = [
  {
    ruta: "/incidents/analyze",
    listo: 'input[type="file"]',
    accion: "analizar un CSV",
    hacer: async (page) => {
      await (await page.$('input[type="file"]')).uploadFile(CSV);
      await page.waitForSelector("#por-categoria, ::-p-text(Resultado del análisis)");
    },
  },
  {
    ruta: "/suppliers",
    listo: 'button[aria-label^="Cambiar la tarifa"]',
    accion: "pulsar «Cambiar»",
    hacer: async (page) => {
      await page.click('button[aria-label^="Cambiar la tarifa"]');
      await page.waitForSelector('input[id^="tarifa-"]');
    },
  },
];

async function iniciarSesion() {
  const respuesta = await fetch(`${BACKOFFICE}/nexova-api/auth/login`, {
    method: "POST",
    body: new URLSearchParams({ username: EMAIL, password: PASSWORD }),
  });
  if (!respuesta.ok) throw new Error(`No se pudo iniciar sesión: ${respuesta.status}`);
  return (await respuesta.json()).access_token;
}

/** Una ventana nueva, sin caché y con la sesión iniciada. */
async function conPagina(navegador, token, trabajo) {
  const contexto = await navegador.createBrowserContext();
  try {
    const page = await contexto.newPage();
    await page.setViewport({ width: 1350, height: 940 });
    await page.evaluateOnNewDocument((t) => localStorage.setItem("nexova.backoffice.token", t), token);
    return await trabajo(page);
  } finally {
    await contexto.close();
  }
}

/** Apunta cada fichero JavaScript que llega y lo que pesa comprimido. */
async function vigilarJs(page) {
  const cdp = await page.createCDPSession();
  const urls = new Map();
  const pesos = new Map();
  await cdp.send("Network.enable");
  cdp.on("Network.responseReceived", ({ requestId, response }) => {
    if (new URL(response.url).pathname.endsWith(".js")) urls.set(requestId, response.url);
  });
  cdp.on("Network.loadingFinished", ({ requestId, encodedDataLength }) => {
    const url = urls.get(requestId);
    if (url && !pesos.has(url)) pesos.set(url, encodedDataLength);
  });
  return () => [...pesos.values()].reduce((suma, n) => suma + n, 0) / 1024;
}

async function medirJs(navegador, token, { ruta, listo, hacer }) {
  return conPagina(navegador, token, async (page) => {
    const total = await vigilarJs(page);
    await page.goto(BACKOFFICE + ruta, { waitUntil: "networkidle0" });
    await page.waitForSelector(listo);
    await page.waitForNetworkIdle({ idleTime: 800 });
    const alAbrir = total();
    await hacer(page);
    await page.waitForNetworkIdle({ idleTime: 800 });
    return { alAbrir, alActuar: total() - alAbrir };
  });
}

/** Lo que usa React DevTools para el Profiler: React avisa de cada render. */
function escucharReact() {
  window.__renders = [];
  window.__REACT_DEVTOOLS_GLOBAL_HOOK__ = {
    supportsFiber: true,
    renderers: new Map(),
    inject: () => 1,
    onCommitFiberUnmount() {},
    onCommitFiberRoot(_id, raiz) {
      window.__renders.push(raiz.current.actualDuration);
    },
  };
}

/** Los renders que provoca una acción, en ms y por orden. */
async function rendersDe(page, accion, espera) {
  await page.evaluate(() => { window.__renders = []; });
  await accion();
  await espera();
  const renders = await page.evaluate(() => window.__renders);
  if (!renders.length || renders[0] === undefined) {
    throw new Error("React no da tiempos: compila el backoffice con `next build --profile`");
  }
  return renders;
}

const ACCIONES = [
  {
    nombre: "Escribir una letra en la entrada de activos",
    ruta: "/inventory/orders/inbound",
    filas: "#asset_id option:not([value=''])",
    veces: 10,
    hacer: (page) => page.type("#supplier", "a"),
    espera: (page) => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => setTimeout(r)))),
  },
  {
    nombre: "Filtrar incidencias por sede",
    ruta: "/incidents",
    filas: "tbody tr",
    veces: 1,
    hacer: async (page) => {
      const valor = await page.$eval("#filtro-branch", (s) => [...s.options].find((o) => o.value && !o.selected).value);
      await page.select("#filtro-branch", valor);
    },
    espera: (page) => page.waitForNetworkIdle({ idleTime: 600 }),
  },
  {
    nombre: "Cambiar el estado de una incidencia",
    ruta: "/incidents",
    filas: "tbody tr",
    veces: 1,
    hacer: async (page) => {
      const [id, valor] = await page.$eval('select[id^="estado-"]', (s) => [s.id, s.options[1].value]);
      await page.select(`[id="${id}"]`, valor);
    },
    espera: (page) => page.waitForNetworkIdle({ idleTime: 600 }),
  },
];

async function medirAccion(navegador, token, { ruta, filas, veces, hacer, espera }) {
  return conPagina(navegador, token, async (page) => {
    await page.evaluateOnNewDocument(escucharReact);
    await page.goto(BACKOFFICE + ruta, { waitUntil: "networkidle0" });
    await page.waitForFunction((s) => document.querySelectorAll(s).length > 1, {}, filas);
    const cuantas = await page.$$eval(filas, (lista) => lista.length);
    const pasadas = [];
    for (let i = 0; i < veces; i++) {
      pasadas.push(await rendersDe(page, () => hacer(page), () => espera(page)));
    }
    return { cuantas, pasadas };
  });
}

const suma = (lista) => lista.reduce((a, b) => a + b, 0);

const token = await iniciarSesion();
const navegador = await puppeteer.launch({ executablePath: process.env.CHROME_PATH });
try {
  console.log("| Pantalla | JS al abrirla | JS al usarlo |\n| --- | ---: | ---: |");
  for (const pantalla of PANTALLAS) {
    const { alAbrir, alActuar } = await medirJs(navegador, token, pantalla);
    console.log(`| \`${pantalla.ruta}\` | ${alAbrir.toFixed(1)} KB | ${alActuar.toFixed(1)} KB (${pantalla.accion}) |`);
  }
  console.log("\n| Acción | Filas | React en total | Cada render |\n| --- | ---: | ---: | --- |");
  for (const accion of ACCIONES) {
    const todas = [];
    let filas = 0;
    for (let i = 0; i < PASADAS; i++) {
      const { cuantas, pasadas } = await medirAccion(navegador, token, accion);
      filas = cuantas;
      todas.push(...pasadas);
    }
    // La pasada mediana, entera: así los renders sueltos suman el total.
    todas.sort((a, b) => suma(a) - suma(b));
    const mediana = todas[Math.floor(todas.length / 2)];
    const detalle = mediana.filter((ms) => ms >= 0.5).map((ms) => ms.toFixed(1)).join(" + ");
    console.log(`| ${accion.nombre} | ${filas} | ${suma(mediana).toFixed(1)} ms | ${detalle} |`);
  }
} finally {
  await navegador.close();
}
