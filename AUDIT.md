# Auditoría de rendimiento de los frontends — diagnóstico

Estado de la web pública ([`uis/website`](./uis/website/)) y del backoffice ([`uis/backoffice`](./uis/backoffice/)) el 23/12/2026, **antes de corregir nada**: qué puntúan, por qué y qué código se repite.

- **El backoffice tiene dos problemas de rendimiento.** El contenido no se pinta hasta que carga el JavaScript (LCP de 3,3-3,6 s en móvil) y la página salta cuando llegan los datos (CLS de hasta 0,149).
- **La web parte de 100 en las cuatro puntuaciones.** Le quedan mejoras de carga, no de nota.
- **El backoffice repite dos piezas:** la carga de datos, en nueve hooks, y el aviso de error, en ocho componentes.

## 1. Puntuaciones iniciales

Mediana de 3 ejecuciones de Lighthouse contra compilaciones de producción. Capturas en [`audit/before/`](./audit/before/) y método en [`audit/README.md`](./audit/README.md).

| Página | Modo | Performance | Accesibilidad | B. prácticas | SEO | LCP | CLS | TBT |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Web · `/` | móvil | 100 | 100 | 100 | 100 | 1,06 s | 0 | 0 ms |
| Web · `/` | escritorio | 100 | 100 | 100 | 100 | 0,25 s | 0 | 0 ms |
| Web · `/application.html` | móvil | 100 | 100 | 100 | 100 | 0,91 s | 0 | 0 ms |
| Web · `/application.html` | escritorio | 100 | 100 | 100 | 100 | 0,25 s | 0 | 0 ms |
| Backoffice · `/login` | móvil | 100 | **96** | 100 | 100 | 0,76 s | 0 | 11 ms |
| Backoffice · `/login` | escritorio | 100 | **96** | 100 | 100 | 0,21 s | 0 | 0 ms |
| Backoffice · `/` (panel) | móvil | **93** | **96** | 100 | 100 | **3,25 s** | 0,029 | 8 ms |
| Backoffice · `/` (panel) | escritorio | 99 | **96** | 100 | 100 | 0,72 s | 0,069 | 0 ms |
| Backoffice · `/incidents` | móvil | **91** | **96** | 100 | 100 | **3,56 s** | 0 | 10 ms |
| Backoffice · `/incidents` | escritorio | **94** | **96** | 100 | 100 | 0,74 s | **0,149** | 0 ms |

Objetivos: Performance ≥ 90, LCP < 2,5 s, CLS < 0,1, INP < 200 ms. Lighthouse no mide el INP sin interacciones; su indicador más cercano, el TBT, no pasa de 11 ms. El TTFB tampoco es un problema: entre 2 y 21 ms en local y 130-160 ms contra el VPS.

## 2. Problemas y causa raíz

Ordenados por su efecto en las métricas principales.

| # | Dónde | Problema | Afecta a | Prioridad |
| --- | --- | --- | --- | --- |
| B1 | Backoffice | El contenido espera a la hidratación | LCP | Alta |
| B2 | Backoffice | La página salta al llegar los datos | CLS | Alta |
| B3 | Backoffice | Textos con poco contraste | Accesibilidad | Media |
| B4 | Backoffice | Se precarga una fuente que casi no se usa | Carga inicial | Media |
| B5 | Backoffice | El icono es el de la plantilla de Next.js y pesa 26 KB | Carga inicial | Baja |
| W1 | Web | La hoja de estilos bloquea el primer pintado | FCP, LCP | Media |
| W2 | Web | La caché trata igual el HTML y los archivos estáticos | Despliegues y visitas repetidas | Media |
| W3 | Web | `validation.js` se sirve sin minificar | Peso | Baja |

### B1. El contenido espera a la hidratación

**Síntoma.** En móvil, el LCP es de 3,25 s en el panel y 3,56 s en incidencias. En los dos casos el elemento es un párrafo de texto fijo: ni una imagen ni un dato de la API.

**Causa.** [`AuthGuard`](./uis/backoffice/components/AuthGuard.tsx#L57-L63) envuelve todo el layout protegido ([`layout.tsx`, línea 19](<./uis/backoffice/app/(protected)/layout.tsx#L19>)). La sesión está en `localStorage`, que el servidor no puede leer, así que [`useSession`](./uis/backoffice/lib/useSession.ts) devuelve `null` hasta que React hidrata. Con `null`, la guardia sustituye toda la página por «Comprobando la sesión…».

**Pruebas.**

- El único texto visible en el HTML compilado del panel es «Comprobando la sesión…». El párrafo del LCP sí viaja en el archivo, pero dentro de los datos que React necesita para pintarlo después.
- Casi todo el LCP observado del panel es espera a pintar: 188 ms, frente a 6 ms de respuesta del servidor. Lighthouse lo lleva a 3,25 s al simular un móvil con red lenta.
- `/login` usa la misma sesión, pero [`GuestGuard`](./uis/backoffice/components/GuestGuard.tsx) sí pinta su contenido mientras el valor es `null`. Su LCP en móvil es de 0,76 s.

**Corrección propuesta.** Que el HTML inicial lleve ya el contenido fijo y que la guardia siga decidiendo en el navegador. Dos condiciones:

- Sin sesión no se debe ver el panel, ni un instante, antes de ir a `/login`.
- Ningún componente debe pedir datos a la API antes de confirmar que hay sesión.

> Los textos fijos del panel, incluidos los responsables de cada área, ya son legibles hoy sin iniciar sesión en el código fuente de la página. La corrección no lo cambia. Los datos de candidaturas e incidencias no están ahí: los pide el navegador a la API.

**Resultado: aplicada.** El LCP en móvil baja de 3,25 a 0,76 s en el panel y de 3,56 a 0,76 s en incidencias (mediana de 3). El panel pasa de 93 a 100 en Performance. Las dos condiciones se cumplen: un [script en línea](./uis/backoffice/components/InlineScript.tsx) oculta el contenido antes del primer pintado si no hay sesión válida, y [`lib/api.ts`](./uis/backoffice/lib/api.ts) no deja salir ninguna petición sin ella. Comprobado en el navegador sin token, con uno caducado y con uno roto.

Tiene un efecto secundario: incidencias en móvil baja de 91 a 82, con un CLS de 0,383. El salto de B2 ya existía, pero ahora ocurre con la página a la vista y por eso cuenta. Lo corrige B2.

### B2. La página salta al llegar los datos

**Síntoma.** CLS de 0,149 en incidencias (escritorio), por encima del límite de 0,1. En el panel, 0,069 en escritorio y 0,029 en móvil.

**Causa.** Mientras cargan, dos componentes ocupan mucho menos que cuando terminan, y todo lo que hay debajo baja de golpe:

| Componente | Mientras carga | Con datos | Qué se desplaza |
| --- | --- | --- | --- |
| [`IncidentSummaryPanel`](./uis/backoffice/components/IncidentSummaryPanel.tsx#L94-L101) | Una línea de texto | 5 tarjetas y 3 gráficos | Los filtros |
| [`PipelineSummary`](./uis/backoffice/components/PipelineSummary.tsx#L35-L41) | Un recuadro con una frase | 4 tarjetas y el reparto por etapa | «Líneas de negocio» |

En incidencias depende de qué respuesta llegue antes, y por eso la nota de escritorio oscila entre 94 y 100. En el panel el salto tarda más: los datos vienen de un servicio externo y en la medición llegaron a los 755 ms.

**Corrección propuesta.** Un estado de carga con la misma estructura y altura que el resultado. Los títulos y las etiquetas se conocen de antemano; solo faltan los números.

**Resultado: aplicada.** El CLS baja de 0,149 a 0,001 en incidencias (escritorio) y de 0,069 a 0 en el panel. Las dos vistas quedan en 100 en Performance, en móvil y en escritorio, y las tres pasadas de cada una dan la misma nota: ya no depende de qué respuesta llegue antes. Mientras cargan, los dos componentes pintan lo mismo con un «–» en el sitio de cada número. En incidencias, además, la frontera de `Suspense` pasa a rodear solo los filtros y la lista ([`IncidentManager`](./uis/backoffice/components/IncidentManager.tsx)), así que el resumen ya viene en el HTML.

### B3. Textos con poco contraste

**Síntoma.** Accesibilidad de 96 en las tres vistas del backoffice.

**Causa.** `text-slate-500` se eligió para textos secundarios sin comprobarlo sobre los fondos oscuros de la marca. El mínimo exigido es 4,5:1.

| Color de texto | Sobre `marca-950` | Sobre `marca-900` | Sobre `marca-800` |
| --- | --- | --- | --- |
| `slate-500` (antes) | 3,59 | 2,96 | 2,52 |
| `slate-400` | 6,51 | 5,36 | 4,57 |

Lighthouse lo detecta en el pie del [layout protegido](<./uis/backoffice/app/(protected)/layout.tsx#L60>), en el del [layout de acceso](<./uis/backoffice/app/(auth)/layout.tsx#L26>) y en «Estado final» de [`IncidentStatusControl`](./uis/backoffice/components/IncidentStatusControl.tsx#L86). El color aparece en 35 líneas de 19 archivos, también en vistas que no se han medido.

**Corrección propuesta.** Usar `slate-400` en todos los textos, no solo en los tres que marca Lighthouse.

**Resultado: aplicada.** Accesibilidad sube de 96 a 100 en las tres vistas medidas, en móvil y en escritorio, sin cambios en Performance. Además se ha pasado solo la auditoría de accesibilidad de Lighthouse por 19 vistas del backoffice, con sesión y sin ella: 100 en todas. El mínimo queda escrito en las [reglas del backoffice](./.agents/rules/backoffice-nextjs.md).

### B4. Se precarga una fuente que casi no se usa

**Síntoma.** Dos fuentes, de 23 y 30 KB, se descargan con prioridad alta en todas las páginas y compiten con el CSS y el JavaScript.

**Causa.** `next/font` precarga por defecto todo lo que se declara en el [layout raíz](./uis/backoffice/app/layout.tsx). Geist Mono solo se usa en cinco puntos, todos en inventario y en el analizador de CSV. Ninguna de las vistas medidas la necesita.

**Corrección propuesta.** `preload: false` en Geist Mono: se descarga solo donde se usa.

**Resultado: aplicada.** Las tres vistas medidas descargan 23 KB menos (el login, de 265 a 242 KB). Comprobado en el navegador: Geist Mono ya solo se pide en el inventario, y ahí se sigue viendo. El LCP no cambia: B1 ya lo había dejado en el primer pintado, que no espera a las fuentes.

### B5. El icono es el de la plantilla

**Causa.** `app/favicon.ico` era el triángulo de la plantilla de Next.js. Eran cuatro tamaños en un archivo de 26 KB, más del triple que todo el CSS de la aplicación (7,7 KB).

**Corrección propuesta.** Usar el [`favicon.svg`](./uis/website/assets/favicon.svg) de la web, que además es la marca de Nexova.

**Resultado: aplicada.** El icono es ahora [`app/icon.svg`](./uis/backoffice/app/icon.svg), de 429 bytes, y Next.js lo enlaza solo. Las tres vistas medidas descargan 25 KB menos (el login, de 242 a 217 KB). Además, la pestaña ya se reconoce como Nexova.

### W1. La hoja de estilos bloquea el primer pintado

**Síntoma.** Lighthouse estima un ahorro de 110 ms en móvil en las dos páginas.

**Causa.** El navegador no pinta nada hasta descargar [`styles.css`](./uis/website/styles.css) (25,7 KB; 5,6 KB comprimido), y no empieza a pedirlo hasta leer el HTML. Es la cadena de carga más larga de la web. El servidor local no comprime; el del VPS sí, así que el efecto real allí es menor.

**Corrección propuesta.** Medir si compensa incluir el CSS en el propio HTML. Elimina una petición, pero ese CSS deja de guardarse en caché entre páginas. Solo se aplica si la medición lo justifica.

**Resultado: aplicada.** Con la compresión del VPS delante, el LCP en móvil baja de 915 a 766 ms en la portada (mediana de 7) y de 761 a 652 ms en el formulario (mediana de 3). Cada página pesa 5,5 KB comprimidos más, y la web solo tiene dos. El CSS se incrusta con [`inline-css.mjs`](./uis/website/src/inline-css.mjs) al construir la imagen de producción y al publicar en GitHub Pages; los HTML del repositorio no cambian.

### W2. La caché trata igual el HTML y los archivos estáticos

**Síntoma.** En el VPS, tanto la portada como `styles.css` responden con `Cache-Control: max-age=3600`.

**Causa.** [`start.sh`](./uis/start.sh#L34) sirve toda la web con `-c3600`, un único valor para todo. Falla en los dos sentidos:

- **HTML:** es demasiado. Tras un despliegue, quien ya visitó la web puede ver la página antigua hasta una hora.
- **CSS, JavaScript e imágenes:** es poco. Quien vuelve al día siguiente tiene que revalidarlos todos.

**Corrección propuesta.** `no-cache` en el HTML, que obliga a preguntar al servidor si ha cambiado. En el resto, un día de caché y una semana más sirviendo la copia mientras se actualiza (`stale-while-revalidate`). Los nombres de archivo no llevan versión, así que durante ese tiempo puede verse un CSS antiguo con un HTML nuevo; versionar las URL lo evitaría. No cambia la nota de la primera carga.

**Resultado: aplicada, con un cambio.** La caché larga queda solo para las imágenes. El JavaScript también va con `no-cache`: sin versión en el nombre, un día de caché permitiría mezclar un HTML nuevo con un JavaScript antiguo, y preguntar cuesta un `304` sin contenido. El CSS ya no se pide (W1). Está en el [`Caddyfile`](./infra/caddy/Caddyfile), que es quien puede distinguir por tipo de archivo; llega al VPS con el próximo despliegue. En GitHub Pages las cabeceras no se controlan.

### W3. `validation.js` se sirve sin minificar

**Causa.** La web no tiene paso de compilación para JavaScript; solo para CSS. Son 11,8 KB, de los que Lighthouse calcula 5,3 KB sobrantes. El archivo se carga con `defer`, así que no retrasa el pintado.

**Corrección propuesta.** Ninguna por ahora: exige una dependencia o un paso nuevo de compilación para ahorrar 5 KB en una sola página.

### Revisado y descartado

- **Imágenes de la web:** son SVG de 2 KB o menos, con `width` y `height`, y la principal lleva `fetchpriority="high"`.
- **JavaScript sin usar en el backoffice (26 KB):** pertenece al núcleo de Next.js y React, no a código del proyecto.
- **Datos del panel (70 KB):** se descargan 100 candidaturas para contarlas por estado y etapa. La API externa del tracker es la que decide qué devuelve; se pide después de pintar y no afecta al LCP.

## 3. Refactorización: código repetido

### R1. Carga de datos → hook `useApiData`

**Dónde aparece.** En nueve hooks de [`uis/backoffice/hooks/`](./uis/backoffice/hooks/): [`useAssets`](./uis/backoffice/hooks/useAssets.ts), [`useAssetStock`](./uis/backoffice/hooks/useAssetStock.ts), [`useCandidate`](./uis/backoffice/hooks/useCandidate.ts), [`useCandidates`](./uis/backoffice/hooks/useCandidates.ts), [`useIncidents`](./uis/backoffice/hooks/useIncidents.ts), [`useIncidentSummary`](./uis/backoffice/hooks/useIncidentSummary.ts), [`useInventoryOrders`](./uis/backoffice/hooks/useInventoryOrders.ts), [`useNotes`](./uis/backoffice/hooks/useNotes.ts) y [`useSuppliers`](./uis/backoffice/hooks/useSuppliers.ts).

**Por qué es candidato.** Los nueve repiten las mismas piezas: estados de datos, carga y error; un efecto que descarta las respuestas antiguas, y la traducción del error a texto. Ocho añaden un contador para «Reintentar»; `useCandidate` no lo tiene, y por eso la ficha de una candidatura es la única de estas cargas que no se puede reintentar. Descartar respuestas antiguas es fácil de olvidar en el siguiente hook, y el fallo sería mostrar los datos de un filtro anterior.

**Cómo quedaría.**

```ts
// hooks/useApiData.ts
interface ApiData<T> {
  data: T | null;
  setData: Dispatch<SetStateAction<T | null>>; // para cambios optimistas
  isLoading: boolean;
  error: string | null;
  recargar: () => void;
}

/** `pedir` debe ser una función estable, como las de lib/api.ts. */
export function useApiData<P, T>(pedir: (params: P) => Promise<T>, params: P): ApiData<T>;

// hooks/useSuppliers.ts: conserva su nombre y lo que devuelve
export function useSuppliers(filters: SupplierFilters): EstadoProveedores {
  const { data, setData, isLoading, error, recargar } = useApiData(getSuppliers, filters);
  // …solo queda `reemplazar`, que es lo propio de proveedores
}
```

Cada hook conserva su nombre y lo que devuelve, así que los componentes no cambian. `useAssetStock` se queda fuera: no pide nada sin un activo elegido y mantiene el dato anterior si falla. Incluirlo obligaría a añadir opciones que solo usaría él.

**Resultado: aplicada.** Los ocho hooks pasan de 515 líneas a 234 y lo común queda en las 70 de [`useApiData`](./uis/backoffice/hooks/useApiData.ts). Ningún componente cambia. Comprobado en el navegador: error y «Reintentar» en cada listado, una respuesta lenta que llega con el filtro ya cambiado, el cambio optimista que se deshace si la API lo rechaza y el refresco de una sola fila sin volver a pedir la lista. Las tres vistas medidas siguen en 100: es una mejora de mantenimiento, no de velocidad.

### R2. Aviso de error con «Reintentar» → componente `LoadError`

**Dónde aparece.** El mismo bloque, con las mismas clases, está en ocho componentes: [`AssetList`](./uis/backoffice/components/AssetList.tsx#L21), [`CandidateList`](./uis/backoffice/components/CandidateList.tsx#L28), [`IncidentManagerList`](./uis/backoffice/components/IncidentManagerList.tsx#L42), [`InventoryFormParts`](./uis/backoffice/components/InventoryFormParts.tsx#L122), [`InventoryOrderList`](./uis/backoffice/components/InventoryOrderList.tsx#L47), [`PipelineSummary`](./uis/backoffice/components/PipelineSummary.tsx#L45), [`ProfileForm`](./uis/backoffice/components/ProfileForm.tsx#L163) y [`SupplierList`](./uis/backoffice/components/SupplierList.tsx#L27).

**Por qué es candidato.** Solo cambian el título y la función del botón. Cualquier ajuste de color, foco o accesibilidad hay que repetirlo ocho veces.

**Cómo quedaría.**

```tsx
// components/LoadError.tsx
interface Props {
  titulo: string;
  detalle: string;
  onRetry: () => void;
}

// En SupplierList.tsx
if (error) {
  return <LoadError titulo="No se han podido cargar los proveedores" detalle={error} onRetry={recargar} />;
}
```

Quedan fuera los avisos con otro diseño: el de una línea de `IncidentSummaryPanel`, los compactos de `CandidateNotes` y `AssetExitFields`, y las páginas de error de `app/`.

**Resultado: aplicada.** Los ocho bloques son ahora [`LoadError`](./uis/backoffice/components/LoadError.tsx): los ocho componentes pierden 88 líneas y el nuevo tiene 25. El aviso se ve igual y dice lo mismo. Comprobado en las nueve pantallas que lo muestran: sale con su título, «Reintentar» vuelve a pedir los datos y, si la API responde, la pantalla se recupera. Las tres vistas medidas siguen en 100.

### R3. Validación de filtros de la URL → función `valorPermitido`

**Dónde aparece.** En [`useIncidentFilters`](./uis/backoffice/hooks/useIncidentFilters.ts#L13), como función `valido`, y escrita a mano dos veces en [`useCandidateFilters`](./uis/backoffice/hooks/useCandidateFilters.ts#L25) y otras dos en [`useSupplierFilters`](./uis/backoffice/hooks/useSupplierFilters.ts#L19).

**Por qué es candidato.** Es la misma regla: aceptar un valor de la URL solo si está en la lista permitida. La abstracción ya existe; basta con moverla a `lib/` y usarla en los tres. Ahorra poco código, así que va detrás de R1 y R2.

**Resultado: aplicada.** Los tres hooks usan [`valorPermitido`](./uis/backoffice/lib/filters.ts). Comprobado en el navegador: con un valor inventado en la URL las tres listas salen sin filtrar, y con uno válido, filtradas. Las tres vistas medidas siguen en 100.

## 4. Revisión con las skills de rendimiento

Tres skills instaladas en [`.agents/skills/`](./.agents/skills/) y aplicadas a los dos frontends sobre el código, los informes de Lighthouse de la medición inicial y las cabeceras del VPS: [`core-web-vitals`](./.agents/skills/core-web-vitals/SKILL.md), [`performance`](./.agents/skills/performance/SKILL.md) y [`web-perf`](./.agents/skills/web-perf/SKILL.md).

Las skills no etiquetan sus puntos como obligatorios u opcionales. El criterio aquí es:

- **Requerida:** incumple un punto de la skill y hay una medición o una cabecera que lo prueba.
- **Sugerencia:** la skill lo recomienda, pero no hay un fallo medido detrás.

### Correcciones requeridas

| Hallazgo | Skill y criterio | Prueba | Corrección |
| --- | --- | --- | --- |
| El elemento del LCP no se pinta hasta que se ejecuta el JavaScript | `core-web-vitals`: «LCP element in initial HTML (not JS-rendered)» | LCP de 3,25 y 3,56 s en móvil | B1 |
| Contenido que llega tarde sin espacio reservado | `core-web-vitals`, referencia de CLS | CLS de 0,149 en incidencias | B2 |
| El HTML se guarda una hora en caché | `performance`: `no-cache, must-revalidate` para HTML | Cabecera del VPS | W2 (**nuevo**) |
| Los estáticos sin versión caducan en una hora | `performance`: `max-age=86400, stale-while-revalidate=604800` | Cabecera del VPS | W2 |

### Sugerencias

| Sugerencia | Skill | Decisión |
| --- | --- | --- |
| Precargar solo las fuentes críticas | `performance` | Se aplica (B4) |
| Incluir el CSS crítico en el HTML | `core-web-vitals`, `performance` | Medida y aplicada (W1): 109-149 ms menos de LCP en móvil |
| Preparar la página siguiente con Speculation Rules (de la portada al formulario) | `core-web-vitals`, `performance` | No se aplica: el formulario ya tiene un LCP de 0,91 s en móvil |
| Virtualizar las listas largas (la tabla de incidencias tiene 100 filas y la página, 1.682 elementos) | `performance` | No se aplica: la interacción más lenta es de 88 ms |
| Medir con usuarios reales | `performance` | Fuera de alcance: recoger datos de visitas es una decisión de producto |

B3 (contraste) y B5 (icono) no salen de las skills: vienen de Lighthouse y del análisis del código.

### Respuesta a las interacciones (INP)

Lighthouse no interactúa con la página, así que no mide el INP. Se ha medido aparte con [`interaction-audit.mjs`](./scripts/interaction-audit.mjs): clics y pulsaciones reales con la CPU cuatro veces más lenta. Mediana de 3; el límite es 200 ms.

| Página | Interacción | Duración | Las 3 pasadas |
| --- | --- | --- | --- |
| Web · `/` (móvil) | Abrir el menú | 40 ms | 40, 40, 48 |
| Web · `/application.html` | Escribir el nombre | 32 ms | 24, 32, 32 |
| Web · `/application.html` | Enviar el formulario incompleto | 48 ms | 48, 40, 64 |
| Backoffice · `/incidents` | Filtrar por sede | **88 ms** | 72, 88, 88 |
| Backoffice · `/incidents` | Limpiar filtros | 64 ms | 56, 64, 64 |
| Backoffice · `/incidents` | Solo incumplimientos de SLA | 64 ms | 80, 64, 64 |
| Backoffice · `/candidates` | Escribir en el buscador | 32 ms | 40, 32, 32 |
| Backoffice · `/candidates` | Filtrar por estado | 48 ms | 48, 16, 48 |

**No hay problema de INP que corregir.** Es una medición de laboratorio con ocho interacciones; el INP oficial se calcula con visitas reales, y no hay datos de ellas.

### Revisado sin hallazgos

- **Peso:** unos 50 KB por página en la web. En el backoffice, 174-197 KB de JavaScript, 53 KB de fuentes y 7,7 KB de CSS. Todo dentro del presupuesto de la skill `performance`.
- **Servidor:** el VPS responde por debajo de 800 ms y comprime las dos aplicaciones.
- **JavaScript heredado (14 KB) y sin usar (26 KB) en el backoffice:** es del núcleo de Next.js y React, no del proyecto.
- **Animaciones y tareas largas:** solo hay transiciones de color, y una única tarea de 58 ms al cargar el panel.

## 5. Plan de correcciones

Un problema por commit, volviendo a medir la misma página después de cada uno.

1. **Web:** W2, y W1 solo si la medición lo justifica.
2. **Backoffice, métricas:** B1, B2, B3, B4 y B5.
3. **Backoffice, refactorización:** R1 y R2; R3 si no complica la revisión.

Los resultados, con la comparativa antes/después, están en [`REPORT.md`](./REPORT.md).
