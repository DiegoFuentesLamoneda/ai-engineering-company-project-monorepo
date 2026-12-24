# `audit/` — auditoría de rendimiento de los frontends

Mediciones de Lighthouse de la web pública y del backoffice, antes y después de las correcciones.

| Carpeta | Contenido |
| --- | --- |
| [`before/`](./before/) | Estado inicial, medido el 23/12/2026 antes de cambiar una sola línea de los frontends |
| [`after/`](./after/) | Estado final, medido el mismo día con las correcciones aplicadas |
| `before/with-caddy/` · `after/with-caddy/` | La web, en los dos estados, servida a través de Caddy con compresión, como en el VPS |
| [`before/vps/`](./before/vps/) · [`after/vps/`](./after/vps/) | Las páginas públicas en el VPS, antes y después de desplegar. Solo `scores.json` |

En cada una: una captura del informe por página y modo, y `scores.json` con las puntuaciones, las métricas y las auditorías que no llegan al 90 %. En `before/` y `after/`, además, `interactions.json` con la respuesta a clics y pulsaciones. La comparativa comentada está en [`REPORT.md`](../REPORT.md).

## Punto de partida

| Página | Modo | Perf. | Acces. | B. prácticas | SEO | TTFB | LCP | TBT | CLS | Captura |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Web · `/` | móvil | 100 | 100 | 100 | 100 | 5 ms | 1.06 s | 0 ms | 0 | [ver](./before/website-home-mobile.png) |
| Web · `/` | escritorio | 100 | 100 | 100 | 100 | 21 ms | 0.25 s | 0 ms | 0 | [ver](./before/website-home-desktop.png) |
| Web · `/application.html` | móvil | 100 | 100 | 100 | 100 | 6 ms | 0.91 s | 0 ms | 0 | [ver](./before/website-application-mobile.png) |
| Web · `/application.html` | escritorio | 100 | 100 | 100 | 100 | 5 ms | 0.25 s | 0 ms | 0 | [ver](./before/website-application-desktop.png) |
| Backoffice · `/login` | móvil | 100 | 96 | 100 | 100 | 4 ms | 0.76 s | 11 ms | 0 | [ver](./before/backoffice-login-mobile.png) |
| Backoffice · `/login` | escritorio | 100 | 96 | 100 | 100 | 7 ms | 0.21 s | 0 ms | 0 | [ver](./before/backoffice-login-desktop.png) |
| Backoffice · `/` (panel) | móvil | 93 | 96 | 100 | 100 | 5 ms | 3.25 s | 8 ms | 0.029 | [ver](./before/backoffice-panel-mobile.png) |
| Backoffice · `/` (panel) | escritorio | 99 | 96 | 100 | 100 | 2 ms | 0.72 s | 0 ms | 0.069 | [ver](./before/backoffice-panel-desktop.png) |
| Backoffice · `/incidents` | móvil | 91 | 96 | 100 | 100 | 3 ms | 3.56 s | 10 ms | 0 | [ver](./before/backoffice-incidents-mobile.png) |
| Backoffice · `/incidents` | escritorio | 94 | 96 | 100 | 100 | 2 ms | 0.74 s | 0 ms | 0.149 | [ver](./before/backoffice-incidents-desktop.png) |

- **Cada fila es la mediana de 3 ejecuciones.** En el backoffice varían: `/incidents` en móvil dio 78, 91 y 91. Las tres puntuaciones están en `scores.json` (`performanceRuns`).
- **INP no aparece** porque necesita interacciones reales. Lighthouse mide en su lugar el TBT, el tiempo que el hilo principal pasa bloqueado durante la carga. Las interacciones se miden aparte: ninguna pasa de 88 ms de mediana ([detalle](../AUDIT.md#respuesta-a-las-interacciones-inp)).
- **El TTFB es el del servidor local.** Contra el VPS, con `curl`, la web y `/login` responden en 130-160 ms.

## Resultado final

| Página | Modo | Perf. | Acces. | B. prácticas | SEO | TTFB | LCP | TBT | CLS | Captura |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Web · `/` | móvil | 100 | 100 | 100 | 100 | 4 ms | 1.06 s | 0 ms | 0 | [ver](./after/website-home-mobile.png) |
| Web · `/` | escritorio | 100 | 100 | 100 | 100 | 15 ms | 0.26 s | 0 ms | 0 | [ver](./after/website-home-desktop.png) |
| Web · `/application.html` | móvil | 100 | 100 | 100 | 100 | 3 ms | 0.95 s | 0 ms | 0 | [ver](./after/website-application-mobile.png) |
| Web · `/application.html` | escritorio | 100 | 100 | 100 | 100 | 3 ms | 0.26 s | 0 ms | 0 | [ver](./after/website-application-desktop.png) |
| Backoffice · `/login` | móvil | 100 | 100 | 100 | 100 | 5 ms | 0.76 s | 5 ms | 0 | [ver](./after/backoffice-login-mobile.png) |
| Backoffice · `/login` | escritorio | 100 | 100 | 100 | 100 | 3 ms | 0.21 s | 0 ms | 0 | [ver](./after/backoffice-login-desktop.png) |
| Backoffice · `/` (panel) | móvil | 100 | 100 | 100 | 100 | 3 ms | 0.76 s | 5 ms | 0 | [ver](./after/backoffice-panel-mobile.png) |
| Backoffice · `/` (panel) | escritorio | 100 | 100 | 100 | 100 | 3 ms | 0.21 s | 0 ms | 0 | [ver](./after/backoffice-panel-desktop.png) |
| Backoffice · `/incidents` | móvil | 100 | 100 | 100 | 100 | 3 ms | 0.76 s | 9 ms | 0.001 | [ver](./after/backoffice-incidents-mobile.png) |
| Backoffice · `/incidents` | escritorio | 100 | 100 | 100 | 100 | 3 ms | 0.21 s | 0 ms | 0.002 | [ver](./after/backoffice-incidents-desktop.png) |

La web no mejora en esta tabla porque `http-server` no comprime. Detrás de Caddy, que sí lo hace, su LCP en móvil baja de 912 a 763 ms en la portada y de 763 a 657 ms en el formulario ([detalle](../REPORT.md#web-pública)).

## Cómo se mide

Siempre contra compilaciones de producción, con el mismo arranque que [`uis/start.sh`](../uis/start.sh) en modo `production`: `next build` y `next start` en el 3001, y `http-server -c3600` en el 3000. En el VPS, además, Caddy comprime las respuestas de la web; `http-server` en local no lo hace.

- **API aislada:** la API corre con una copia de las incidencias y los proveedores, un Postgres temporal y una cuenta de prueba. No toca Supabase ni las cuentas reales. El panel sí lee las candidaturas del tracker de 4Geeks, un servicio externo.
- **Lighthouse no es dependencia del monorepo.** Se instala en una carpeta aparte y se indica con `LH_DIR`.

```bash
# Una vez, fuera del repositorio
npm install lighthouse@13.9.1 puppeteer-core@26.3.0

# Con la API, la web (:3000) y el backoffice (:3001) ya arrancados
LH_DIR=<esa carpeta> CHROME_PATH=<ruta de Chrome> \
AUDIT_EMAIL=<cuenta de prueba> AUDIT_PASSWORD=<contraseña> \
node scripts/lighthouse-audit.mjs audit/after
```

Un segundo argumento limita las páginas: `node scripts/lighthouse-audit.mjs <salida> backoffice-panel`.

Las interacciones se miden con las mismas variables: `node scripts/interaction-audit.mjs audit/after/interactions.json`. No envía ni modifica datos.

**La web de `after/` es la que se publica**, no la del repositorio: una copia de `uis/website` tras ejecutar `node uis/website/src/inline-css.mjs <copia>`, el mismo paso que da la imagen de producción.

**Las carpetas `with-caddy/`** ponen delante la imagen `caddy:2-alpine` con el `Caddyfile` de cada versión (solo HTTP) y repiten cada página 5 veces: `RUNS=5 WEB_URL=http://localhost:<puerto> node scripts/lighthouse-audit.mjs <salida> website`. La de `before/` se midió al final, con el código anterior a la auditoría.

El backoffice se compila con `NEXT_PUBLIC_NEXOVA_API_URL=/nexova-api` y `NEXOVA_API_INTERNAL_URL=http://127.0.0.1:8000`, como en Docker. **En Windows, desde PowerShell:** Git Bash convierte `/nexova-api` en una ruta de disco, la aplicación no llega a la API y se mide una pantalla de error. El script se detiene si una vista protegida no recibe sus datos.
