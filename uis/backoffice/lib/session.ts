/**
 * La sesión del backoffice: el JWT que devuelve POST /auth/login.
 *
 * Es el único archivo que toca localStorage y sessionStorage. El resto de la aplicación
 * pregunta aquí si hay sesión, nunca lee la clave a mano.
 *
 * Por qué localStorage: lo fija el ticket AUTH-02. Tiene un coste conocido:
 * cualquier script que se ejecute en la página puede leerlo, así que un XSS
 * se llevaría el token. Lo acotan la caducidad corta del token (30 minutos,
 * la decide la API) y que solo viaja a nuestra API, nunca a la del tracker.
 *
 * "Sesión válida" significa: hay token y su fecha de caducidad no ha pasado.
 * Aquí no se comprueba la firma: el navegador no tiene el secreto, ni debe
 * tenerlo. La firma la comprueba la API en cada petición, y si no vale
 * responde 401 y lib/api.ts cierra la sesión.
 */

const TOKEN_KEY = "nexova.backoffice.token";

/** Clave en sessionStorage del identificador de sesión para la telemetría. */
const SESSION_ID_KEY = "nexova.backoffice.session";

/** Nombre del evento con el que esta pestaña avisa de que la sesión cambió. */
const SESSION_EVENT = "nexova:session";

/**
 * localStorage solo existe en el navegador. Durante el renderizado en el
 * servidor no hay ni window, y a veces el navegador lo bloquea (modo privado
 * estricto, cookies desactivadas) y acceder lanza un error.
 */
function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  return storage()?.getItem(TOKEN_KEY) ?? null;
}

/**
 * Por qué terminó la última sesión en esta pestaña:
 * - "logout": la persona pulsó "Cerrar sesión". Se vuelve a /login sin más.
 * - "ended": caducó, la API la rechazó (401) o se cerró en otra pestaña. Se
 *   vuelve a /login con un aviso y con la página en la que estaba.
 */
export type SessionEndReason = "logout" | "ended";

let ultimoCierre: SessionEndReason | null = null;

export function lastSessionEnd(): SessionEndReason | null {
  return ultimoCierre;
}

export function saveToken(token: string): void {
  try {
    storage()?.setItem(TOKEN_KEY, token);
  } catch {
    // Almacenamiento lleno o bloqueado: sin guardar el token no hay sesión,
    // y quien llama (el login) enseña su propio mensaje.
    throw new Error("No se ha podido guardar la sesión en este navegador.");
  }
  ultimoCierre = null;
  notifyChange();
}

/**
 * Abre una sesión: un login. Guarda el token y estrena identificador de sesión.
 *
 * Cambiar la contraseña también trae un token nuevo, pero la persona sigue en
 * la misma sesión: ahí se usa saveToken().
 */
export function startSession(token: string): void {
  const userId = readClaims(token)?.sub;
  if (userId) createSessionId(userId);
  saveToken(token);
}

export function clearToken(reason: SessionEndReason = "ended"): void {
  try {
    storage()?.removeItem(TOKEN_KEY);
  } catch {
    // Si el navegador bloquea el almacenamiento, el aviso a la pestaña sigue
    // haciendo falta: la sesión se da por cerrada igualmente.
  }
  forgetSessionId();
  ultimoCierre = reason;
  notifyChange();
}

/** Lo que se usa del token: la caducidad y la cuenta (su UUID). */
interface TokenClaims {
  exp: number | null;
  sub: string | null;
}

/**
 * Lee el contenido de un JWT sin verificarlo.
 *
 * Un JWT son tres trozos separados por puntos: cabecera, contenido y firma.
 * Los dos primeros son JSON en base64url, legibles por cualquiera: un JWT
 * está firmado, no cifrado. Devuelve null si el token no tiene esa forma.
 */
function readClaims(token: string): TokenClaims | null {
  const partes = token.split(".");
  if (partes.length !== 3) return null;

  try {
    // base64url usa - y _ en lugar de + y /, y no lleva el relleno "=" que
    // exige atob(). Se deshace antes de decodificar.
    const base64 = partes[1].replace(/-/g, "+").replace(/_/g, "/");
    const relleno = "=".repeat((4 - (base64.length % 4)) % 4);
    const contenido: unknown = JSON.parse(atob(base64 + relleno));
    if (typeof contenido !== "object" || contenido === null) return null;

    return {
      exp: "exp" in contenido && typeof contenido.exp === "number" ? contenido.exp : null,
      sub: "sub" in contenido && typeof contenido.sub === "string" ? contenido.sub : null,
    };
  } catch {
    return null;
  }
}

/**
 * Milisegundos que le quedan a la sesión, o null si no hay sesión válida
 * (sin token, token mal formado o ya caducado).
 */
export function sessionTimeLeft(now: number = Date.now()): number | null {
  const token = getToken();
  if (!token) return null;

  const exp = readClaims(token)?.exp ?? null;
  if (exp === null) return null;

  // exp viene en segundos desde 1970 (estándar JWT); Date.now(), en milisegundos.
  const restante = exp * 1000 - now;
  return restante > 0 ? restante : null;
}

export function hasValidSession(): boolean {
  return sessionTimeLeft() !== null;
}

/** UUID de la cuenta con la sesión abierta, o null si no hay sesión válida. */
export function getUserId(): string | null {
  const token = getToken();
  if (!token || !hasValidSession()) return null;
  return readClaims(token)?.sub ?? null;
}

// --- Identificador de sesión -------------------------------------------------
//
// Un UUID al azar que agrupa los eventos de telemetría de una misma sesión. No
// sale del token ni da acceso a nada. Vive en sessionStorage: aguanta una
// recarga, es distinto en cada pestaña y desaparece al cerrarla.

function sessionIdStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

/** Se guarda junto a su cuenta: "cuenta:sesión". */
function createSessionId(userId: string): string | null {
  try {
    const almacen = sessionIdStorage();
    if (!almacen) return null;
    const id = crypto.randomUUID();
    almacen.setItem(SESSION_ID_KEY, `${userId}:${id}`);
    return id;
  } catch {
    // Sin poder guardarlo, cada evento tendría el suyo y no agruparía nada:
    // mejor ninguno. Y un login no puede fallar por esto.
    return null;
  }
}

function forgetSessionId(): void {
  try {
    sessionIdStorage()?.removeItem(SESSION_ID_KEY);
  } catch {
    // Bloqueado: tampoco se pudo guardar.
  }
}

/**
 * Identificador de la sesión abierta en esta pestaña, o null si no hay login.
 *
 * Con el token recién caducado aún lo devuelve: el evento que cuenta que la
 * sesión ha caducado pertenece a esa sesión. Lo borra clearToken().
 */
export function getSessionId(): string | null {
  const token = getToken();
  const userId = token ? readClaims(token)?.sub : null;
  if (!userId) return null;

  const [cuenta, id] = (sessionIdStorage()?.getItem(SESSION_ID_KEY) ?? "").split(":");
  if (cuenta === userId && id) return id;

  // Hay sesión, pero no se abrió aquí: una pestaña nueva, u otra pestaña que
  // ha entrado con otra cuenta.
  return hasValidSession() ? createSessionId(userId) : null;
}

/**
 * Oculta el elemento que contiene al script si no hay sesión válida.
 *
 * Es hasValidSession() en versión de una línea, para ejecutarla antes del
 * primer pintado, cuando este módulo todavía no se ha descargado (ver
 * InlineScript y AuthGuard). Si cambia la regla de arriba, cambia aquí. Ante
 * cualquier error (token mal formado, almacenamiento bloqueado), oculta.
 */
export const HIDE_WITHOUT_SESSION_SCRIPT = `(function(){var c=document.currentScript.parentElement,ok=false;try{var p=localStorage.getItem(${JSON.stringify(TOKEN_KEY)}).split(".");ok=p.length===3&&JSON.parse(atob(p[1].replace(/-/g,"+").replace(/_/g,"/"))).exp*1000>Date.now()}catch(e){}c.hidden=!ok})()`;

function notifyChange(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(SESSION_EVENT));
  }
}

/**
 * Avisa cuando la sesión cambia, en esta pestaña o en otra.
 *
 * - En esta pestaña, saveToken() y clearToken() lanzan SESSION_EVENT.
 * - En otra pestaña, el navegador lanza "storage" al cambiar localStorage.
 *   Así, cerrar sesión en una pestaña la cierra en todas.
 *
 * Devuelve la función que deja de escuchar. Tiene la forma que espera
 * useSyncExternalStore de React.
 */
export function subscribeToSession(onChange: () => void): () => void {
  const onStorage = (event: StorageEvent) => {
    if (event.key !== TOKEN_KEY && event.key !== null) return;
    // Para esta pestaña, un cierre en otra pestaña es una sesión que terminó
    // sin que aquí se pidiera ("ended"); un login en otra, una sesión nueva.
    ultimoCierre = event.newValue ? null : "ended";
    if (!event.newValue) forgetSessionId();
    onChange();
  };

  window.addEventListener(SESSION_EVENT, onChange);
  window.addEventListener("storage", onStorage);

  return () => {
    window.removeEventListener(SESSION_EVENT, onChange);
    window.removeEventListener("storage", onStorage);
  };
}
