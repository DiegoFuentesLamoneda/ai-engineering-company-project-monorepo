/**
 * Mide cuánto tarda cada frontend en responder a interacciones reales (INP).
 *
 *   node scripts/interaction-audit.mjs [archivo de salida .json]
 *
 * Lighthouse carga la página pero no la toca, así que no da INP: solo TBT, que
 * es una aproximación. Aquí se hacen clics y pulsaciones de verdad, con la CPU
 * cuatro veces más lenta (el mismo factor que Lighthouse en móvil), y se lee la
 * duración que da el navegador con la API Event Timing.
 *
 * Es una medición de laboratorio: el INP oficial sale de usuarios reales.
 * No envía ni modifica datos. Mismos requisitos y variables que
 * lighthouse-audit.mjs.
 */

import { writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [salida] = process.argv.slice(2);
if (!process.env.LH_DIR || !process.env.CHROME_PATH) {
  console.error("Uso: LH_DIR=… CHROME_PATH=… node scripts/interaction-audit.mjs [salida.json]");
  process.exit(1);
}

const require = createRequire(path.join(path.resolve(process.env.LH_DIR), "package.json"));
const { default: puppeteer } = await import(pathToFileURL(require.resolve("puppeteer-core")).href);

const WEB = process.env.WEB_URL ?? "http://localhost:3000";
const BACKOFFICE = process.env.BACKOFFICE_URL ?? "http://localhost:3001";
const RUNS = Number(process.env.RUNS ?? 3);
const MOVIL = { width: 412, height: 823, isMobile: true, hasTouch: true };
const ESCRITORIO = { width: 1350, height: 940 };

const clic = (selector) => (page) => page.locator(selector).click();
const teclear = (selector, texto) => async (page) => {
  await page.focus(selector);
  await page.keyboard.type(texto, { delay: 120 });
};
/** Cambia un desplegable con el teclado: page.select() no genera interacción. */
const siguienteOpcion = (selector) => async (page) => {
  await page.focus(selector);
  await page.keyboard.press("ArrowDown");
  // El valor sale de la URL: hay que esperar a que la navegación termine.
  await page.waitForFunction((s) => document.querySelector(s).value, { timeout: 5000 }, selector);
};

// El formulario se mide en escritorio: a 412 px, Chrome sin ventana no pinta tras
// una pulsación hasta que otra cosa le obliga, y la duración saldría falsa.
const ESCENARIOS = [
  { nombre: "website-home", url: `${WEB}/`, vista: MOVIL, listo: "#boton-menu", pasos: [
    ["Abrir el menú móvil", clic("#boton-menu")],
  ] },
  { nombre: "website-application", url: `${WEB}/application.html`, vista: ESCRITORIO, listo: "form", pasos: [
    ["Escribir el nombre", teclear('[name="nombre_completo"]', "Ana")],
    ["Enviar el formulario incompleto", clic('form button[type="submit"]')],
  ] },
  { nombre: "backoffice-incidents", url: `${BACKOFFICE}/incidents`, vista: ESCRITORIO, sesion: true,
    listo: "tbody tr", pasos: [
      ["Filtrar por sede", siguienteOpcion("#filtro-branch")],
      ["Limpiar filtros (vuelven las 100 filas)", clic("::-p-text(Limpiar filtros)")],
      ["Solo incumplimientos de SLA", clic("button[aria-pressed]")],
    ] },
  { nombre: "backoffice-candidates", url: `${BACKOFFICE}/candidates`, vista: ESCRITORIO, sesion: true,
    listo: 'input[type="search"]', pasos: [
      ["Escribir en el buscador", teclear('input[type="search"]', "ana")],
      ["Filtrar por estado", siguienteOpcion('select[aria-label="Filtrar por estado"]')],
    ] },
];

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

function observar() {
  window.__eventos = [];
  window.__tareas = [];
  new PerformanceObserver((lista) => {
    for (const e of lista.getEntries()) if (e.interactionId) window.__eventos.push([e.startTime, e.duration]);
  }).observe({ type: "event", durationThreshold: 16, buffered: true });
  new PerformanceObserver((lista) => {
    for (const t of lista.getEntries()) window.__tareas.push(Math.round(t.duration));
  }).observe({ type: "longtask" });
}

async function recorrer(escenario, token) {
  const navegador = await puppeteer.launch({ executablePath: process.env.CHROME_PATH });
  try {
    const page = await navegador.newPage();
    await page.setViewport(escenario.vista);
    if (escenario.sesion) {
      await page.goto(`${BACKOFFICE}/favicon.ico`);
      await page.evaluate((t) => localStorage.setItem("nexova.backoffice.token", t), token);
    }
    await page.goto(escenario.url, { waitUntil: "networkidle0" });
    await page.waitForSelector(escenario.listo);
    await page.evaluate(observar);
    await page.emulateCPUThrottling(4);

    const resultado = [];
    for (const [accion, hacer] of escenario.pasos) {
      const inicio = await page.evaluate(() => {
        window.__eventos = [];
        window.__tareas = [];
        return performance.now();
      });
      await hacer(page);
      // Margen para que lleguen los datos y se pinte la lista nueva.
      await page.waitForNetworkIdle({ idleTime: 800 });
      const { eventos, tareas } = await page.evaluate(() => ({
        eventos: window.__eventos, tareas: window.__tareas,
      }));
      if (eventos.some(([empieza]) => empieza < inicio)) {
        throw new Error(`«${accion}» ha recogido una interacción del paso anterior`);
      }
      if (!eventos.length) throw new Error(`«${accion}» no ha registrado ninguna interacción`);
      const duraciones = eventos.map(([, duracion]) => duracion);
      resultado.push({ accion, ms: Math.max(...duraciones), tareaMs: Math.max(0, ...tareas) });
    }
    return resultado;
  } finally {
    await navegador.close();
  }
}

const mediana = (lista) => [...lista].sort((a, b) => a - b)[Math.floor(lista.length / 2)];

const token = await iniciarSesion();
const filas = [];
for (const escenario of ESCENARIOS) {
  const pasadas = [];
  for (let i = 0; i < RUNS; i++) pasadas.push(await recorrer(escenario, token));
  escenario.pasos.forEach(([accion], i) => {
    const ms = pasadas.map((p) => p[i].ms);
    const tareas = pasadas.map((p) => p[i].tareaMs);
    const fila = {
      page: escenario.nombre, action: accion,
      interactionMs: mediana(ms), interactionRuns: ms,
      longestTaskMs: mediana(tareas), longestTaskRuns: tareas,
    };
    filas.push(fila);
    console.log(JSON.stringify(fila));
  });
}
if (salida) await writeFile(salida, `${JSON.stringify(filas, null, 2)}\n`);
