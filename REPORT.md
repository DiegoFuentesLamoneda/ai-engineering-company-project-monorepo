# Auditoría de rendimiento de los frontends — resultados

Qué se ha corregido en la web pública ([`uis/website`](./uis/website/)) y en el backoffice ([`uis/backoffice`](./uis/backoffice/)), y cuánto ha mejorado. El diagnóstico, con la causa de cada problema, está en [`AUDIT.md`](./AUDIT.md).

- **Backoffice: 100 en las cuatro puntuaciones, en las tres vistas medidas.** Partía de 91-100 en Performance y de 96 en Accesibilidad. El LCP en móvil baja un 77-79 % y la página ya no salta al cargar.
- **Web: sigue en 100, el máximo, así que la mejora no se ve en la nota.** Se ve en el LCP en móvil, que baja un 14-16 % en las condiciones del VPS.
- **Lo que más impacto ha tenido es B1:** el contenido fijo del backoffice se pinta sin esperar a que React arranque.

Todas las mediciones son del 23/12/2026, con Lighthouse 13.9.1 y contra compilaciones de producción en local. Cada cifra es la mediana de 3 ejecuciones, o de 5 en la web detrás de Caddy. Método en [`audit/README.md`](./audit/README.md).

## 1. Antes y después

### Backoffice

| Vista | Modo | Performance | Accesibilidad | LCP | CLS | Peso | Capturas |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/login` | móvil | 100 → 100 | 96 → **100** | 0,76 → 0,76 s | 0 → 0 | 265 → 217 KB | [antes](./audit/before/backoffice-login-mobile.png) · [después](./audit/after/backoffice-login-mobile.png) |
| `/login` | escritorio | 100 → 100 | 96 → **100** | 0,21 → 0,21 s | 0 → 0 | 265 → 217 KB | [antes](./audit/before/backoffice-login-desktop.png) · [después](./audit/after/backoffice-login-desktop.png) |
| `/` (panel) | móvil | 93 → **100** | 96 → **100** | 3,25 → **0,76 s** | 0,029 → 0 | 351 → 307 KB | [antes](./audit/before/backoffice-panel-mobile.png) · [después](./audit/after/backoffice-panel-mobile.png) |
| `/` (panel) | escritorio | 99 → **100** | 96 → **100** | 0,72 → **0,21 s** | 0,069 → 0 | 359 → 314 KB | [antes](./audit/before/backoffice-panel-desktop.png) · [después](./audit/after/backoffice-panel-desktop.png) |
| `/incidents` | móvil | 91 → **100** | 96 → **100** | 3,56 → **0,76 s** | 0 → 0,001 | 308 → 264 KB | [antes](./audit/before/backoffice-incidents-mobile.png) · [después](./audit/after/backoffice-incidents-mobile.png) |
| `/incidents` | escritorio | 94 → **100** | 96 → **100** | 0,74 → **0,21 s** | 0,149 → **0,002** | 316 → 272 KB | [antes](./audit/before/backoffice-incidents-desktop.png) · [después](./audit/after/backoffice-incidents-desktop.png) |

Buenas prácticas y SEO estaban en 100 y siguen en 100. La nota también es más estable: `/incidents` en móvil daba 78, 91 y 91 en tres pasadas seguidas, y ahora da 100 en las tres.

### Web pública

La web se ha medido en dos condiciones, porque el resultado depende de si el servidor comprime. En las dos, las cuatro puntuaciones son 100 antes y después.

**Detrás de Caddy, con compresión, como en el VPS:**

| Página | Modo | FCP | LCP | Capturas |
| --- | --- | --- | --- | --- |
| `/` | móvil | 762 → 656 ms | 912 → **763 ms** | [antes](./audit/before/with-caddy/website-home-mobile.png) · [después](./audit/after/with-caddy/website-home-mobile.png) |
| `/` | escritorio | 214 → 182 ms | 214 → **182 ms** | [antes](./audit/before/with-caddy/website-home-desktop.png) · [después](./audit/after/with-caddy/website-home-desktop.png) |
| `/application.html` | móvil | 763 → 657 ms | 763 → **657 ms** | [antes](./audit/before/with-caddy/website-application-mobile.png) · [después](./audit/after/with-caddy/website-application-mobile.png) |
| `/application.html` | escritorio | 214 → 181 ms | 214 → **181 ms** | [antes](./audit/before/with-caddy/website-application-desktop.png) · [después](./audit/after/with-caddy/website-application-desktop.png) |

**Solo con el servidor local, sin compresión (como la medición inicial):**

| Página | Modo | LCP | Capturas |
| --- | --- | --- | --- |
| `/` | móvil | 1.057 → 1.059 ms | [antes](./audit/before/website-home-mobile.png) · [después](./audit/after/website-home-mobile.png) |
| `/` | escritorio | 251 → 260 ms | [antes](./audit/before/website-home-desktop.png) · [después](./audit/after/website-home-desktop.png) |
| `/application.html` | móvil | 908 → 952 ms | [antes](./audit/before/website-application-mobile.png) · [después](./audit/after/website-application-mobile.png) |
| `/application.html` | escritorio | 250 → 257 ms | [antes](./audit/before/website-application-desktop.png) · [después](./audit/after/website-application-desktop.png) |

**Sin compresión no hay mejora, y el formulario empeora 44 ms.** El CSS va ahora dentro del HTML: se ahorra una petición, pero el HTML pesa 26 KB más. Comprimido son solo 5,5 KB y compensa. Cuenta el primer caso, porque el VPS comprime.

### Ya en producción, en el VPS

Desplegado el 23/12/2026 y medido justo antes y justo después contra las direcciones públicas (mediana de 3):

| Página | Modo | Performance | Accesibilidad | FCP | LCP |
| --- | --- | --- | --- | --- | --- |
| Web · `/` | móvil | 100 → 100 | 100 → 100 | 911 → **807 ms** | 911 → 908 ms |
| Web · `/` | escritorio | 100 → 100 | 100 → 100 | 250 → 221 ms | 250 → **221 ms** |
| Web · `/application.html` | móvil | 100 → 100 | 100 → 100 | 911 → 807 ms | 911 → **807 ms** |
| Web · `/application.html` | escritorio | 100 → 100 | 100 → 100 | 249 → 221 ms | 249 → **221 ms** |
| Backoffice · `/login` | móvil | 100 → 100 | 96 → **100** | 960 → 967 ms | 960 → 967 ms |
| Backoffice · `/login` | escritorio | 100 → 100 | 96 → **100** | 293 → 287 ms | 293 → 287 ms |

El formulario confirma la mejora medida en local. **En la portada en móvil solo mejora el primer pintado:** su LCP queda igual (911 → 908 ms), a diferencia de lo medido en local. Datos completos en [`before`](./audit/before/vps/scores.json) y [`after`](./audit/after/vps/scores.json).

### Respuesta a las interacciones (INP)

Ocho interacciones con la CPU cuatro veces más lenta; el límite es 200 ms. La más lenta pasa de 88 a 72 ms (filtrar incidencias por sede). Las demás cambian 32 ms como mucho, en los dos sentidos, dentro de lo que varía una pasada a otra. No había un problema de INP y las correcciones no lo han creado. Detalle en [`before`](./audit/before/interactions.json) y [`after`](./audit/after/interactions.json).

## 2. Correcciones aplicadas

Una por commit, volviendo a medir después de cada una.

| # | Problema | Corrección | Efecto medido | Commit |
| --- | --- | --- | --- | --- |
| B1 | El contenido esperaba a que React arrancara | El HTML ya lleva el contenido fijo; un [script en línea](./uis/backoffice/components/InlineScript.tsx) lo oculta antes de pintar si no hay sesión | LCP en móvil: panel 3,25 → 0,76 s, incidencias 3,56 → 0,76 s | `0780aa0` |
| B2 | La página saltaba al llegar los datos | Los resúmenes ocupan su tamaño final desde el principio, con «–» en lugar de cada número | CLS de incidencias en escritorio: 0,149 → 0,002 | `8f462d1` |
| B3 | Textos secundarios con poco contraste | `slate-400` en lugar de `slate-500` en todo el backoffice | Accesibilidad: 96 → 100 | `740d0d1` |
| B4 | Se precargaba una fuente que casi no se usa | Geist Mono solo se descarga donde aparece | 23 KB menos por vista | `88c52b5` |
| B5 | El icono era el de la plantilla de Next.js | Icono de Nexova en SVG | 25 KB menos por vista | `4c8d20e` |
| W1 | El CSS retrasaba el primer pintado de la web | [`inline-css.mjs`](./uis/website/src/inline-css.mjs) lo incrusta en las páginas al publicarlas | LCP en móvil, con compresión: 912 → 763 ms y 763 → 657 ms | `66047bc` · `73879f7` |
| W2 | El HTML se guardaba una hora en caché | Caché por tipo de archivo en el [`Caddyfile`](./infra/caddy/Caddyfile) | No cambia la nota: evita ver la web antigua tras un despliegue | `bca1df8` |

W3 (minificar `validation.js`) no se aplica: exige un paso de compilación nuevo para ahorrar 5 KB en una página.

### Refactorización

| # | Código repetido | Ahora | Resultado | Commit |
| --- | --- | --- | --- | --- |
| R1 | La carga de datos, en ocho hooks | Custom Hook [`useApiData`](./uis/backoffice/hooks/useApiData.ts) | De 515 líneas a 234, más 70 comunes. Ningún componente cambia | `5af38f1` |
| R2 | El aviso de error con «Reintentar», en ocho componentes | Componente [`LoadError`](./uis/backoffice/components/LoadError.tsx) | 88 líneas menos en los ocho; el nuevo tiene 25 | `1506050` |
| R3 | La validación de los filtros de la URL, en tres hooks | Función [`valorPermitido`](./uis/backoffice/lib/filters.ts) | Una sola regla | `f3faf45` |

**R1, R2 y R3 no aceleran nada.** Las tres vistas ya estaban en 100 y siguen igual. Lo que ganan es mantenimiento: un arreglo en la carga de datos o en el aviso de error se hace una vez, no ocho.

## 3. Qué ha tenido más impacto

1. **B1, con diferencia.** Quita 2,5-2,8 s de LCP en móvil, y es lo que sube el panel de 93 a 100. No había nada que optimizar en el sentido habitual: ni imágenes ni consultas lentas. El texto ya estaba descargado y la página esperaba a comprobar la sesión para mostrarlo.
2. **B2, inseparable de B1.** Al adelantar el contenido, el salto que antes quedaba oculto pasó a verse: incidencias en móvil **bajó de 91 a 82**, con un CLS de 0,383. B2 lo corrige y deja las dos vistas en 100. Se vio porque se medía después de cada cambio.
3. **B3.** Es la única que sube una nota en las seis mediciones del backoffice, y mejora la lectura en vistas que ni se habían medido.
4. **W1.** Entre 106 y 149 ms menos de LCP en móvil en una web que ya era rápida.
5. **B4 y B5.** 48 KB menos por vista, sin efecto en las métricas en estas condiciones.

## 4. Sin regresiones

- **Backoffice:** `typecheck`, `lint` y `build` sin errores. Recorrido en el navegador con sesión, sin sesión, con un token caducado y con uno roto; carga, error y «Reintentar» en cada listado; filtros válidos e inventados en la URL.
- **Accesibilidad:** 100 en 19 vistas del backoffice, no solo en las tres medidas.
- **Estructura:** ningún frontend cambia de arquitectura, de rutas ni de dependencias.

## 5. Límites de estos resultados

- **Son de laboratorio.** No hay datos de visitas reales, y el INP oficial solo sale de ellas.
- **En el VPS no se han medido las vistas con sesión**, para no crear una cuenta de prueba en producción.
- **GitHub Pages está pendiente.** Su paso nuevo se ejecutará por primera vez al llegar a `main`.
- **La primera carga del backoffice sigue pesando 217-314 KB.** La mayor parte es el núcleo de Next.js y React; lo que Lighthouse aún señala ahí no es código del proyecto.
- **La medición inicial de la web con Caddy se hizo al final**, sobre el código anterior a la auditoría, para comparar las dos versiones en las mismas condiciones.
