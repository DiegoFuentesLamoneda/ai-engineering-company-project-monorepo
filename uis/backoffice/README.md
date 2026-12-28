# Backoffice de Nexova Solutions

La **aplicación interna** de Nexova: el sitio donde el equipo trabaja, frente a
[`uis/website`](../website/), que es la cara pública de la empresa.

Hoy cubre las **operaciones de selección**, el **análisis de incidencias de soporte**, el
**directorio de proveedores**, el **inventario de equipos y materiales**, el **reporte semanal de desempeño** y el **informe técnico de telemetría**, detrás de un **login**. A medida que avancen los hitos irá albergando el
resto de capacidades internas —formación, soporte, RR. HH.— como secciones nuevas, en lugar de
crear una aplicación por cada una.

Hitos 3 y 4 y proyectos «Analizador de Incidencias», «Directorio de Proveedores», «Conectando
el Candado» (AUTH-02), «La Pieza Que Faltaba» (AUTH-03) y «Hito 5 — Backoffice: Interfaz de
Gestión de Inventario» del proyecto transversal de AI Engineering · 4Geeks Academy.

---

## Qué hace

### Acceso (`/login`, `/register`, `/forgot-password`, `/reset-password`)

Todo el backoffice pide sesión. Las cuentas son las de la API propia,
[`services/api`](../../services/api/), que debe estar arrancada.

- **Entrar** con email y contraseña (`POST /auth/login`). El token se guarda en `localStorage`.
- **Crear cuenta** (`POST /users`) con email y contraseña, y nombre, teléfono y dirección
  opcionales. Después entra sola.
- Los errores salen **bajo cada campo**. Un email ya registrado se marca en el campo email; un
  login fallido dice solo «Email o contraseña incorrectos.», sin aclarar cuál de los dos.
- **Sin sesión**, cualquier vista protegida lleva a `/login?next=<ruta>` y, al entrar, vuelve
  a esa ruta. Con sesión, las cuatro pantallas de acceso llevan al panel.
- **Olvidé la contraseña** (enlace «¿Olvidaste tu contraseña?» en `/login`): `/forgot-password`
  pide el email (`POST /auth/forgot-password`) y responde siempre «Si esa dirección está
  registrada, recibirás un enlace en breve.», tenga cuenta o no. Después el formulario queda
  desactivado. Solo un fallo de red o de la API sale como error.
- **Contraseña nueva** con el enlace del email: `/reset-password?token=…` pide la contraseña dos
  veces y no llama a la API si no coinciden (`POST /auth/reset-password`). Si sale bien, lleva a
  `/login` con el aviso «Contraseña actualizada». Si el enlace no vale (inventado, caducado o ya
  usado), muestra el error de la API y un enlace para pedir otro.
- **Cerrar sesión** borra el token y lleva a `/login`. Si la sesión termina sola (caduca a los
  30 minutos, la API responde `401` o se cierra en otra pestaña), `/login` lo explica.

Vistas protegidas: `/`, `/candidates`, `/candidates/new`, `/candidates/[id]`,
`/candidates/[id]/edit`, `/incidents`, `/incidents/analyze`, `/incidents/new`, `/suppliers`, `/suppliers/new`, `/inventory/…`, `/telemetry`, `/reporting`, `/account/profile` y
`/account/change-password`.

### Mi perfil (`/account/profile`)

- El **email** de la cuenta, que no se cambia desde aquí.
- **Nombre, teléfono y dirección**, editables (`PUT /profiles/me`). Dejar un campo vacío lo
  borra.
- El nombre del menú de sesión, arriba a la derecha, se actualiza al guardar, sin recargar.
- Un enlace a **Cambiar la contraseña**.

### Cambiar la contraseña (`/account/change-password`)

- Pide la contraseña actual, la nueva y la nueva otra vez (`POST /auth/change-password`).
- Antes de llamar a la API comprueba que la confirmación coincide, la longitud mínima y que la
  nueva no sea igual que la actual. Si algo falla, no se envía nada.
- Si la actual no es correcta, el mensaje de la API sale bajo ese campo y la sesión sigue igual.
- Si sale bien, se guarda el token nuevo que devuelve la API y se sigue dentro. Las sesiones
  abiertas en otros navegadores o equipos se cierran en su siguiente petición.
- En el menú lateral sigue marcado «Mi perfil»: es parte de la cuenta.

### Panel (`/`)

Vista de entrada con el estado del trabajo en curso:

- **Proceso activo**: puesto, sede, perfil buscado y quién lo ha solicitado.
- **Estado del proceso en vivo**: candidaturas por estado y reparto por etapa, leídos de la API.
- **Líneas de negocio y áreas** de la empresa, con sus responsables y el tamaño de cada equipo.

Los datos de empresa salen de [`CONTEXT.md`](../../CONTEXT.md) a través de
[`lib/company.ts`](./lib/company.ts); los del proceso, de la API.

### Candidaturas (`/candidates`)

El Talent Pipeline Tracker, que sustituye la hoja de cálculo compartida con la que se gestionaba
el proceso de **Asistente de Dirección** (sede de Valencia):

- **Listado** de candidaturas con nombre, puesto, estado y etapa.
- **Filtros** por estado y por etapa, y **búsqueda** por nombre o email, sin recargar la página.
- **Detalle** de cada candidatura con todos sus datos.
- **Cambio de estado y etapa** desde el detalle (`PATCH`).
- **Notas internas**: listar, añadir y eliminar.
- **Alta** de nuevas candidaturas (`POST`) y **edición** de las existentes (`PUT`).

### Análisis de incidencias (`/incidents/analyze`)

Análisis de la exportación CSV del helpdesk de soporte al cliente:

- **Subida** del CSV arrastrándolo a la zona de carga o eligiéndolo con el selector de archivos.
- **Totales**: registros leídos, válidos e inválidos.
- **Registros no válidos por tipo**: cuántos incumplen cada regla y, desplegable, en qué línea
  del fichero está cada uno.
- **Desglose por categoría y por estado**, con número de tickets y porcentaje sobre los válidos.
- **Índice de satisfacción**: media de los tickets cerrados y reparto de puntuaciones del 1 al 5.
- **Descarga** de `results.csv`, el mismo fichero que genera `scripts/analyze.py`.

El análisis lo hace la API propia, [`services/api`](../../services/api/), que debe estar
arrancada (ver su README). El email de los clientes no aparece en ninguna parte del resultado.

### Incidencias (`/incidents`)

La lista del gestor de incidencias centralizado: todas las incidencias, la más reciente primero.

- **Resumen arriba**: cuántas hay en cada estado y cuántas son incumplimientos de SLA, cada
  cifra con un enlace a la lista ya filtrada, y el reparto por sede, por quién la reporta y por
  categoría. Son los totales de todas las incidencias, no de los filtros activos.
- **Filtros** por estado, quién la reporta, sede y categoría, guardados en la URL:
  `/incidents?branch=miami_office&status=open` es «lo de Miami sin empezar», y se puede pasar
  como enlace.
- **«Solo incumplimientos de SLA»**: un botón que activa el filtro de las incidencias críticas
  con un clic. En la tabla, esas filas llevan la categoría marcada en rojo.
- **Cambio de estado en la fila.** El desplegable solo ofrece los cambios que permite el ciclo de
  vida (*Abierta* → *En curso* o *Descartada*; *En curso* → *Resuelta* o *Descartada*). Las
  resueltas y descartadas dicen «Estado final».
- **Estados de la pantalla**: cargando, error con «Reintentar» y vacío, con un texto distinto si
  no hay incidencias o si los filtros no dejan ninguna.
- Desde la cabecera se registra una incidencia nueva o se abre el análisis del CSV del helpdesk.

### Nueva incidencia (`/incidents/new`)

El formulario del gestor de incidencias centralizado: la primera pieza de la herramienta que
sustituye los correos sueltos, los Excel por oficina y las llamadas.

- **Campos**: título (hasta 120 caracteres), descripción (hasta 2000), categoría, quién la
  reporta y sede, todos obligatorios. Título y descripción llevan contador.
- **Ayuda en cada desplegable**: al elegir categoría u origen se lee su descripción del briefing.
- **La sede siempre está a la vista**, con las cuatro oficinas del briefing. Si la reporta
  *Personal de una oficina*, el campo se resalta; si no, la ayuda dice que se use Central.
- **Validación en el navegador** antes de enviar, y los errores de la API bajo su campo.
- Mientras se envía, el botón se desactiva y dice «Registrando…». Al registrarla, el formulario
  se vacía y un aviso confirma el título registrado.

La incidencia nace *Abierta*: el estado no se elige al registrarla.

### Proveedores (`/suppliers`)

El directorio de proveedores externos de las dos oficinas, que sustituye la hoja de cálculo de
Patricia:

- **Tabla** con nombre, país, categorías, tarifa mensual, renovación del contrato y estado.
- **Filtros** por país y por categoría, combinables y sin recargar la página.
- **Cambio de tarifa** en la propia fila, con la fecha del último cambio debajo.
- **Suspender y reactivar** desde la fila. Los suspendidos se ven atenuados y con la etiqueta en
  rojo.
- **Aviso de renovación**: los contratos que renuevan en los próximos 60 días llevan una marca y
  el contador de arriba dice cuántos son.
- **Alta** de proveedores (`/suppliers/new`) con validación en el navegador y los errores de la
  API bajo su campo.

Los datos los guarda la API propia, [`services/api`](../../services/api/), en TinyDB. Para
tener datos de ejemplo, `uv run seed` desde `services/api` (ver su README).

### Inventario (`/inventory/…`)

La interfaz de la API de inventario del ticket **NXV-0201**: equipos y materiales de Valencia y
Miami. El stock nunca se escribe: es el neto de entradas menos salidas, y lo calcula la API.

| Ruta | Qué hace | Endpoint |
| --- | --- | --- |
| `/inventory/products` | Activos con su stock en color, la leyenda de los umbrales y, en cada fila, «+ Entrada» y «− Salida» con el activo ya elegido | `GET /inventory/products` |
| `/inventory/orders/inbound` | Registrar una entrada de activos (entrega recibida), con su costo unitario en la moneda de la oficina. Confirmación y formulario limpio al guardar; el error de la API, en un aviso | `POST /inventory/orders/inbound` |
| `/inventory/orders/outbound` | Registrar una salida (asignación o consumo). Muestra el stock del activo elegido antes de escribir la cantidad, avisa si se supera y enseña el `400` junto a la cantidad | `GET /inventory/products/{id}` · `POST /inventory/orders/outbound` |
| `/inventory/orders` | Historial de solo lectura: tipo, activo, cantidad, detalle, oficina, fecha y `user_uuid` | `GET /inventory/orders` |

**Umbrales del código de color** (decididos el 14/12/2026, en
[`lib/inventory.ts`](./lib/inventory.ts)): rojo «Sin stock» con 0 unidades, ámbar «Stock bajo»
de 1 a 5, verde «Disponible» con 6 o más. Uno solo para todas las categorías.

Las cuatro páginas cuelgan de `(protected)/`: sin sesión llevan a `/login?next=…`. Los datos están
en Postgres (Supabase); para cargar los del ticket, `uv run --env-file .env seed-inventory
<email>` desde `services/api` (ver su README).

| Activos | Salida: aviso de stock | Salida: `400` de la API |
| --- | --- | --- |
| ![Activos con su stock](../../docs/screenshots/backoffice-inventory-products.png) | ![Aviso en el cliente](../../docs/screenshots/backoffice-inventory-outbound-warning.png) | ![400 junto a la cantidad](../../docs/screenshots/backoffice-inventory-outbound-400.png) |

Más capturas en [`docs/screenshots/`](../../docs/screenshots/) (`backoffice-inventory-*`).

### Telemetría (`/telemetry`)

El informe técnico de los últimos 7 días, de `GET /telemetry/report`: el período y una tabla por
métrica (eventos por día, tasa de error, tiempo de carga y fallos de inicio de sesión). Qué mide
cada una, en [`services/telemetry/README.md`](../../services/telemetry/README.md).

- **Solo para administradores, y lo decide la API.** El enlace del menú lo ve todo el mundo; a
  quien no lo es, la página le enseña el mensaje del `403`.
- **Días y horas en UTC**, como los agrupa la API. En hora local, un evento de madrugada
  parecería de otro día.
- **Tablas HTML y barras CSS**, sin librería de gráficos.

![Informe técnico de telemetría](../../docs/screenshots/backoffice-telemetry-report.png)

### Reporte semanal (`/reporting`)

El «Reporte Semanal de Desempeño por Oficina y Programa», para Laura (CEO) y Elena (Gerente de
L&D). Lee `GET /reporting/weekly-office-program-performance`, que calcula el
[pipeline de negocio](../../data/pipelines/README.es.md), y enseña una tabla con barras por cada KPI del
BRIEFING: costo de material, kits entregados, frecuencia de escasez y frecuencia de variación de costo.

- **La semana va en la URL** (`?week_start=2026-12-14`), así un enlace abre siempre la misma. Una
  fecha que no sea lunes se lleva a su lunes. Sin fecha, la última semana calculada.
- **Euros y dólares no se suman.** Cada oficina va en su moneda, y las barras del costo se comparan
  solo dentro de ella. Las de los otros KPIs comparten escala entre oficinas.
- **«—» no es cero:** ese programa no tuvo actividad en esa oficina. Una semana sin calcular y una
  semana sin actividad tienen cada una su aviso.
- **Si el último cálculo falló, la página lo dice.** Un aviso ámbar encima del reporte, con la fecha
  del intento, a partir de `GET /reporting/pipeline-runs/latest`. No enseña el error técnico, y si
  esa ruta no responde el reporte se ve igual, sin aviso.
- **Programas nuevos sin tocar código:** los conocidos tienen nombre en `lib/labels.ts`; el resto se
  lee del identificador, sin guiones.
- **Solo para administradores, y lo decide la API**, como en Telemetría.

![Reporte semanal por oficina y programa, con datos de prueba](../../docs/screenshots/backoffice-reporting.png)

![Aviso de que la última actualización falló, con datos de prueba](../../docs/screenshots/backoffice-reporting-aviso.png)

---

## Stack

| Pieza | Versión |
| --- | --- |
| Next.js (App Router) | 16 |
| React | 19 |
| TypeScript | 5 |
| Tailwind CSS | 4 |

Sin librerías de gestión de estado: el estado vive en la URL y en los componentes.

---

## Puesta en marcha

```bash
npm install
cp .env.example .env.local   # en PowerShell: Copy-Item .env.example .env.local
npm run dev
```

La app queda en `http://localhost:3000`.

### Variables de entorno

| Variable | Descripción |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | URL base de la API del tracker |
| `NEXT_PUBLIC_NEXOVA_API_URL` | URL base de la API propia, [`services/api`](../../services/api/) (`http://localhost:8000` en local). Sin ella no se puede entrar: la usan el login, el perfil, incidencias, proveedores e inventario. En Docker vale `/nexova-api`, una ruta del propio backoffice |
| `NEXOVA_API_INTERNAL_URL` | Solo en Docker, y sin `NEXT_PUBLIC_`: no llega al navegador. Activa el proxy de [`next.config.ts`](./next.config.ts), que reenvía `/nexova-api/*` a la API por nombre de servicio (`http://api:8000`). Sin ella no hay proxy. Ver [`infra/README.es.md`](../../infra/README.es.md) |
| `NEXT_PUBLIC_TELEMETRY_ENDPOINT` | URL completa a la que se envían los eventos de telemetría (`http://localhost:8000/telemetry/events` en local, `/nexova-api/telemetry/events` en Docker). Vacía o sin declarar, la telemetría está apagada |

> El enunciado del inventario propone `NEXT_PUBLIC_INVENTORY_API_URL`. No se añade: el inventario
> vive en la misma API que todo lo demás, y una segunda variable con el mismo valor solo daría
> otra cosa que configurar y que se puede desincronizar (decidido con Diego el 14/12/2026).

`.env.local` **no se versiona**. `.env.example` sí, como plantilla.

> El prefijo `NEXT_PUBLIC_` incrusta la variable en el bundle del navegador: es pública.
> Nunca debe usarse para credenciales.

### Comandos

| Comando | Qué hace |
| --- | --- |
| `npm run dev` | Servidor de desarrollo |
| `npm run build` | Build de producción |
| `npm start` | Sirve el build (`npm start -- -p 3001` para otro puerto) |
| `npm run typecheck` | Comprueba tipos (`tsc --noEmit`) |
| `npm run lint` | ESLint |

---

## Estructura

```
app/                         Rutas (App Router)
  layout.tsx                 Layout raíz: html, fuentes y fondo, común a todas las vistas
  icon.svg                   Icono de la pestaña, el mismo que el de la web pública
  (auth)/                    Vistas sin sesión. El grupo no aparece en la URL
    layout.tsx               Tarjeta centrada con el logotipo y GuestGuard
    login/                   Entrar
    register/                Crear cuenta
    forgot-password/         Pedir el enlace para restablecer la contraseña
    reset-password/          Elegir la contraseña nueva con el enlace del email
  (protected)/               Vistas con sesión. El grupo no aparece en la URL
    layout.tsx               AuthGuard, barra lateral, cabecera con el menú de sesión y pie
    page.tsx                 Panel de entrada
    candidates/              Listado
    candidates/new/          Alta
    candidates/[id]/         Detalle
    candidates/[id]/edit/    Edición
    incidents/               Lista del gestor de incidencias
    incidents/analyze/       Análisis de incidencias (CSV)
    incidents/new/           Alta de incidencia en el gestor
    suppliers/               Directorio de proveedores
    suppliers/new/           Alta de proveedor
    inventory/products/      Activos del inventario con su stock
    inventory/orders/        Historial de órdenes (solo lectura)
    inventory/orders/inbound/   Registrar una entrada de activos
    inventory/orders/outbound/  Registrar una salida de activos
    telemetry/               Informe técnico de telemetría
    reporting/               Reporte semanal por oficina y programa
    account/profile/         Mi perfil
    account/change-password/ Cambiar la contraseña con la actual
instrumentation-client.ts    Escucha los errores no gestionados antes de que arranque React
components/
  AppNav.tsx                 Navegación entre secciones
  AuthGuard.tsx              Sin sesión, a /login?next=…; cierra la sesión cuando caduca
  TelemetryListener.tsx      Pantallas vistas y tiempos de carga; no pinta nada
  PendingNumber.tsx          El «–» que guarda el sitio de una cifra mientras se pide
  InlineScript.tsx           Script que se ejecuta antes del primer pintado (lo usa AuthGuard)
  GuestGuard.tsx             Con sesión, fuera de las pantallas de acceso
  SessionMenu.tsx            Quién ha entrado y «Cerrar sesión»
  LoginNotice.tsx            Avisos de /login según ?reason=
  LoginForm.tsx              Formulario de entrada
  RegisterForm.tsx           Formulario de alta de cuenta
  ForgotPasswordForm.tsx     Pedir el enlace de restablecimiento
  ResetPasswordForm.tsx      Contraseña nueva con el token de ?token=
  ProfileForm.tsx            Formulario de Mi perfil
  ChangePasswordForm.tsx     Cambiar la contraseña con la actual
  FormField.tsx              Campo con etiqueta y error accesible, común a los formularios
  LoadError.tsx              Aviso de carga fallida con «Reintentar», común a listados y formularios
  BrandLogo.tsx              Logotipo de Nexova, en línea
  PipelineSummary.tsx        Estado del proceso en vivo
  Candidate*.tsx             Interfaz del tracker
  Incident*.tsx              Análisis del CSV de incidencias (subida, resultado, descarga)
  IncidentForm.tsx           Alta de incidencia en el gestor
  IncidentManager*.tsx       Gestor de incidencias: contenedor, filtros y tabla
  IncidentRow.tsx            Una fila de la tabla; con memo, solo se repinta la que cambia
  IncidentSummaryPanel.tsx   Totales del gestor; si fallan, un aviso y la lista sigue
  IncidentStatusControl.tsx  Estado de una incidencia y cambio al siguiente
  Supplier*.tsx              Filtros, tabla, edición por fila y alta de proveedores
  SupplierRateForm.tsx       Formulario de tarifa; se descarga al ir a pulsar «Cambiar»
  AssetList.tsx              Tabla de activos con el stock en color y las acciones por fila
  StockBadge.tsx             Stock con su nivel (color y texto) y la leyenda de los umbrales
  AssetEntryForm.tsx         Formulario de entrada de activos
  AssetExitForm.tsx          Formulario de salida: solo coloca las piezas; la lógica está en useAssetExitForm
  AssetExitFields.tsx        Bloques de la salida: panel de stock, tipo, cantidad con aviso y 400, «Asignado a»
  InventoryFormParts.tsx     Piezas de los dos formularios: selector de activo, avisos y confirmación
  InventoryOrderList.tsx     Historial de entradas y salidas
  TelemetryReportView.tsx    Informe técnico: el período y las columnas de cada métrica
  MetricTable.tsx            Una métrica del informe: título, pregunta y tabla
  FailedRunNotice.tsx        Aviso de que el último cálculo del reporte falló
  WeeklyPerformanceView.tsx  Reporte semanal: el período y los cuatro KPIs
  WeekSelector.tsx           Desplegable de la semana, guardada en la URL
  KpiByOfficeTable.tsx       Un KPI: total por oficina y una barra por programa
hooks/                       Lógica de datos reutilizable
  useApiData.ts              Base de los hooks de carga: pide, reintenta y descarta las respuestas tardías
  useIncidentAnalysis.ts     Estado del análisis: fichero, carga, error y resultado
  useIncidentFilters.ts      Filtros del gestor leídos de la URL y validados
  useIncidents.ts            Lista del gestor: carga, reintento y cambio de estado optimista
  useIncidentSummary.ts      Resumen del gestor, que se vuelve a pedir tras cada cambio
  useSupplierFilters.ts      Filtros de proveedores leídos de la URL y validados
  useSuppliers.ts            Listado de proveedores: carga, error y refresco de una fila
  useAssets.ts               Activos con su stock: la tabla y los desplegables
  useAssetStock.ts           Stock del activo elegido, pedido a la API al cambiar la selección
  useAssetExitForm.ts        Formulario de salida: valores, validación, envío y respuesta a cada error
  useFormTelemetry.ts        Sigue un formulario: empezado, fallido, completado o abandonado
  useFilterTelemetry.ts      Apunta los filtros y las búsquedas de un listado
  useInventoryOrders.ts      Entradas y salidas juntas, de la más reciente a la más antigua
  useTelemetryReport.ts      Informe técnico de telemetría
  useLatestPipelineRun.ts    Última corrida del pipeline; null si no se sabe
  useWeeklyPerformance.ts    Reporte de una semana; distingue «sin calcular» de un fallo
lib/
  api.ts                     Cliente único de las dos APIs; pone el token y cierra la sesión ante un 401
  session.ts                 Token en localStorage, caducidad y cuenta leídas del JWT, sessionId de la pestaña y aviso entre pestañas
  telemetry.ts               track(): única entrada de la telemetría. Cola, lotes, reintentos y sendBeacon
  telemetry-inventory.ts     Eventos de inventario: de la respuesta de la API a las propiedades del plan
  telemetry-forms.ts         Formularios empezados y abandonados
  telemetry-errors.ts        Errores no gestionados, con huella y sin mensaje
  telemetry-routes.ts        Nombre de cada pantalla sin IDs, y su sección
  session-end.ts             Cierra una sesión caducada o rechazada, y lo apunta antes de borrar el token
  request-id.ts              Identificador de la petición a la que pertenece un evento
  useSession.ts              Hook: ¿hay sesión válida? (useSyncExternalStore)
  auth-routes.ts             Rutas de acceso y validación de ?next=
  account.ts                 Validación de los datos de cuenta y aviso de perfil actualizado
  company.ts                 Datos de empresa tomados de CONTEXT.md
  labels.ts                  Etiquetas de dominio en español
  format.ts                  Formato de fechas, importes, números y porcentajes
  weeks.ts                   Semanas de lunes a domingo, en UTC
  filters.ts                 Validación de los filtros que llegan en la URL
  suppliers.ts               Reglas del BRIEFING: moneda por país y aviso de renovación
  inventory.ts               Todas las llamadas a /inventory y los umbrales de stock
types/auth.ts                Contrato de la API de cuentas y perfiles en TypeScript
types/candidate.ts           Contrato de la API del tracker en TypeScript
types/incident.ts            Contrato del análisis de incidencias (CSV) en TypeScript
types/incident-manager.ts    Contrato del gestor de incidencias en TypeScript
types/supplier.ts            Contrato de la API de proveedores en TypeScript
types/inventory.ts           Contrato de la API de inventario (Asset, AssetEntry, AssetExit)
types/telemetry.ts           Sobre de los eventos de telemetría
types/telemetry-report.ts    Contrato del informe técnico (GET /telemetry/report)
types/reporting.ts           Contrato del reporte semanal (GET /reporting/…)
```

Las páginas son Server Components; `"use client"` se aplica solo en los componentes que
necesitan interacción, para reducir el JavaScript enviado al navegador.

---

## Contrato de la API

Esta sección describe la API del tracker. Las de incidencias y proveedores están documentadas en
[`services/api/README.md`](../../services/api/README.md).

Explorado con Postman antes de escribir código. Lo relevante:

| Endpoint | Respuesta |
| --- | --- |
| `GET /records` | `{ total, page, limit, data[] }` |
| `GET /records/:id` | Objeto plano, **sin** `notes` (solo `notes_count`) |
| `GET /records/:id/notes` | `{ data[], meta: { total } }` |
| `POST /records` | `201` + objeto. Nace como `received` / `pending` |
| `PATCH /records/:id` | Objeto completo. Solo `status` y `stage` |
| `PUT /records/:id` | Objeto completo. **Exige todos los campos obligatorios** |
| `DELETE` | `204` **sin cuerpo** |

Comportamientos a tener en cuenta:

- Un **filtro inválido o una página inexistente devuelven `200` con `data: []`**, no un error.
  Por eso `Status` y `Stage` son tipos cerrados en TypeScript y los valores que llegan por
  la URL se validan antes de usarse.
- Hay **dos formatos de error distintos**, ambos con código 422:
  `{ error, details: { campo } }` y `{ detail: [ { loc, msg } ] }`. `lib/api.ts` los
  normaliza a un único `ApiError`.
- La API **valida tipos pero no sentido**: acepta 7000 años de experiencia. La validación
  razonable se hace en el formulario.

---

## Decisiones tomadas

**Estado en la URL.** Los filtros y la búsqueda viven en query params. Así los enlaces son
compartibles, `F5` no pierde el contexto y volver desde el detalle mantiene los filtros. Como
efecto secundario, el componente de filtros y el listado no se pasan props: cada uno lee la URL.

**Sin librería de estado.** No hace falta: no hay estado global que compartir. La sesión vive en
`localStorage` y se lee con `useSyncExternalStore`; el perfil guardado se avisa con un evento del
navegador (`nexova:profile`).

**La telemetría tiene una sola puerta.** Un componente llama a `track(evento, propiedades)` y nada
más. [`lib/telemetry.ts`](./lib/telemetry.ts) añade los identificadores y la hora, junta los eventos y
los envía cada 10 s o al llegar a 20. Al ocultar la página usa `sendBeacon`. Si el envío falla,
reintenta a los 2, 4 y 8 s y después descarta el lote: medir nunca puede estorbar a quien trabaja.
Es el único `fetch` fuera de `lib/api.ts`, porque ahí un fallo de la telemetría podría cerrar la
sesión o contarse a sí mismo. Los nombres y propiedades válidos están en
[`event-schemas.json`](../../docs/telemetry/event-schemas.json).

### Telemetría: qué se captura y dónde

Dieciocho eventos del [plan](../../docs/telemetry/telemetry-plan.md). Los marcados con ● son los obligatorios del BRIEFING.

| Evento | Cuándo | Quién lo captura |
| --- | --- | --- |
| ● `inbound_order_created` · ● `kit_cost_variance_detected` | La API confirma una entrada | [`AssetEntryForm`](./components/AssetEntryForm.tsx) |
| ● `outbound_order_created` · ● `stock_threshold_triggered` | La API confirma una salida | [`useAssetExitForm`](./hooks/useAssetExitForm.ts) |
| ● `direct_stock_edit_rejected` | La API rechaza escribir `current_stock` | [`lib/inventory.ts`](./lib/inventory.ts) |
| `order_validation_failed` · `order_rejected` | Una orden no pasa el formulario o la rechaza la API | Los dos formularios de órdenes |
| `page_viewed` · `page_load_recorded` | Se abre una pantalla · carga desde cero (LCP, FCP y TTFB) | [`TelemetryListener`](./components/TelemetryListener.tsx) |
| `web_vital_recorded` | Al ocultar la página: si el contenido salta (CLS) y cuánto tarda en responder a un clic (INP) | [`TelemetryListener`](./components/TelemetryListener.tsx) |
| `login_succeeded` · `login_failed` | Alguien entra · el intento falla, con su motivo. También la entrada automática tras el registro | `login()` en [`lib/api.ts`](./lib/api.ts) |
| `frontend_error_captured` | `window.onerror`, promesa sin capturar o error al pintar | [`instrumentation-client.ts`](./instrumentation-client.ts), [`error.tsx`](./app/error.tsx) y [`global-error.tsx`](./app/global-error.tsx) |
| `api_request_failed` | Una API no da una respuesta utilizable. Un 4xx o un 5xx no cuenta: es de la API | [`lib/api.ts`](./lib/api.ts) |
| `session_expired` | La sesión acaba sin que nadie la cierre | [`lib/session-end.ts`](./lib/session-end.ts) |
| `form_started` · `form_abandoned` | Se empieza un formulario · se deja a medias | [`useFormTelemetry`](./hooks/useFormTelemetry.ts) |
| `list_filtered` | Se filtra o se busca en un listado, sin el texto buscado | [`useFilterTelemetry`](./hooks/useFilterTelemetry.ts) |

- **El inventario se traduce en un solo archivo**, [`lib/telemetry-inventory.ts`](./lib/telemetry-inventory.ts): el proveedor y el empleado no salen nunca.
- **Un material sin categoría no emite, y sin programa no emite órdenes creadas**: el plan exige esos datos. Hoy solo le pasa al papel, que no es material de formación ni de incorporación.
- **De un login fallido salen el motivo y la pantalla**, nunca el email ni la contraseña. Que caduque la sesión no es un intento de entrar: tiene su propio evento, `session_expired`.
- **CLS e INP miden toda la visita**, que puede pasar por varias pantallas: `route` es aquella en la que ocurrió el salto o el clic lento. El navegador puede corregir una medida ya enviada; con el mismo `metric_id` vale la última.
- **De un error viaja una huella, no el mensaje**, que podría llevar el nombre de un candidato.
- **`direct_stock_edit_rejected` casi nunca saltará**: ninguna pantalla deja editar el stock.

**Etiquetas de dominio separadas.** `lib/labels.ts` traduce los valores de la API a las
etiquetas del `CONTEXT` de Nexova. Los valores crudos (`in_progress`, `offer_presented`) nunca
aparecen en pantalla.

**Refresco sin recargar.** `PATCH`, `POST` y `PUT` devuelven el objeto actualizado y se usa esa
respuesta para refrescar la vista, en lugar de lanzar una segunda petición.

**No hay borrado de candidaturas.** La API lo permite, pero en un proceso de selección no se
borra a un candidato: se marca como **Descartada**. Borrar destruiría la trazabilidad y las
notas de las entrevistas. `deleteCandidate()` existe en el cliente por si más adelante hiciera
falta para una solicitud de supresión de datos (RGPD), pero no se expone en la interfaz.

**Tema oscuro fijo.** Usa los tokens de marca de `uis/website` (`marca-*`, `acento-*`). Soportar
claro y oscuro obligaría a verificar el contraste dos veces en cada componente.

**Sin paginación.** Se piden 100 candidaturas de una vez (`limit=100`). Con el volumen actual
(~100 registros) es suficiente y evita el problema de sincronizar la página con los filtros. Si
el volumen creciera, habría que paginar y resetear la página al cambiar un filtro.

**Móvil con scroll horizontal.** La tabla no se adapta a pantallas pequeñas. Es una decisión
consciente: la herramienta se usa desde el puesto de trabajo. La alternativa sería una vista de
tarjetas por debajo de 768 px.

**Altura de la tabla con un valor fijo.** En escritorio solo hace scroll la tabla, con
`calc(100vh-20rem)`. Es un número mágico: si crece la cabecera hay que ajustarlo —al añadir el
pie del layout hubo que subirlo de 17rem a 20rem—. La solución robusta sería una cadena de
contenedores flex con `min-h-0`.

**Layout propio, distinto del de la web pública.** Barra lateral de navegación en escritorio,
cabecera con las secciones en móvil y un pie permanente recordando que las candidaturas y las
notas son información sobre personas. La web pública tiene su propia cabecera y su propio pie,
pensados para un visitante; aquí el usuario es alguien que trabaja ocho horas con la herramienta
y necesita saber siempre dónde está. Comparten la identidad visual —los mismos tokens `marca-*`
y `acento-*`, el mismo logotipo— pero no el layout.

**Los datos de empresa, en un módulo con su fuente citada.** `lib/company.ts` recoge las líneas
de negocio, las áreas y el proceso activo tal y como están en `CONTEXT.md`. Tenerlos en un solo
sitio evita que se repitan por los componentes y deja explícito de dónde sale cada cifra. Por la
misma razón el responsable de Ventas aparece sin asignar: el briefing lo nombra de dos formas
distintas, así que la interfaz lo dice en vez de elegir.

**El desglose del panel avisa cuando es parcial.** La API pagina y se piden 100 candidaturas. Si
hubiera más, el reparto por estado y etapa sería el de esa muestra, no el total, y el panel lo
dice en pantalla. Un panel que enseña números parciales como si fueran totales miente, y a
partir de ahí nadie se fía de ninguno.

**Incidencias: el navegador no calcula nada.** Totales, porcentajes y media llegan hechos de la
API, que usa el mismo paquete que el script (`packages/shared/incident-analysis`). Si el front volviera a
calcular, habría dos implementaciones que con el tiempo darían cifras distintas.

**El análisis no vive en la URL.** A diferencia de los filtros del tracker, un fichero no cabe en
un enlace. El resultado está en el estado del componente: al recargar la página hay que volver a
subir el CSV.

**La subida va en `FormData` sin `Content-Type` a mano.** El navegador pone
`multipart/form-data` con su *boundary*, la marca que separa las partes del cuerpo. Fijar la
cabecera a mano la pierde y la API no sabría leer el fichero.

**La descarga pasa por `fetch`, no por un enlace directo.** Así un 404 (no hay análisis) o la API
caída se muestran como un mensaje en pantalla, y no como una pestaña con un JSON de error.

**Las reglas de validación, con etiqueta en español.** Los códigos de la API
(`closed_without_score`, `invalid_email`…) se traducen en `lib/labels.ts`, como los estados del
tracker. La excepción consciente es el error de columnas que faltan: nombra las columnas tal y
como se llaman en la cabecera del CSV, porque es lo que hay que corregir en el fichero.

**Proveedores: etiquetas aprobadas, no inventadas.** El BRIEFING define los valores de país,
categoría y estado, pero no su texto en español. Las etiquetas de `lib/labels.ts` las aprobó Diego
el 11/11/2026 antes de escribirlas. La excepción consciente es la moneda: se muestra `EUR` o
`USD`, el código ISO que usa contabilidad, y en los importes el símbolo (`450,00 €`).

**Gestor de incidencias: dos vocabularios con el mismo nombre.** El analizador del CSV ya tenía
`IncidentStatus` e `IncidentCategory` (`OPEN`, `TECHNICAL`…). Los del gestor son otros valores,
así que sus tipos se llaman `IncidentManagerStatus` e `IncidentManagerCategory`, viven en
[`types/incident-manager.ts`](./types/incident-manager.ts) y sus etiquetas llevan el prefijo
`MANAGER_` en `lib/labels.ts`.

**Gestor de incidencias: etiquetas aprobadas y sedes literales.** Las sedes son la tabla
«Oficinas de Nexova» del briefing, tal cual, para que *Remoto* no se confunda con *Central* ni con
*Valencia — Operaciones*. Estados, categorías y orígenes no tienen nombre corto en el briefing:
sus etiquetas las aprobó Diego el 19/11/2026. Las descripciones de la ayuda sí son literales.

**Gestor de incidencias: solo en español.** El briefing pide versión bilingüe solo si la interfaz
ya la tenía. El backoffice no la tiene: todas sus etiquetas están en español.

**Los errores del gestor se escriben a partir de un código.** El `400` del gestor trae, por cada
campo, un `code` estable (`missing`, `too_long`, `invalid_choice`…) además del mensaje.
`lib/api.ts` los guarda en `fieldCodes` y el formulario escribe su propio texto llano («Falta el
título»). El mensaje de la API («El campo 'title' es obligatorio») está pensado para quien la usa
directamente, no para quien rellena el formulario.

**Los desplegables del gestor empiezan vacíos.** Con *Central* preseleccionada, una incidencia de
Miami se quedaría en Valencia por no mirar el campo. Vacío, hay que elegir.

**El cambio de estado es optimista.** Al elegir el estado nuevo, la fila cambia en el acto y el
`PATCH` va detrás. Si la API lo rechaza, la fila vuelve a como estaba y aparece el error debajo.
Si lo acepta, la fila se sustituye por la que devuelve la API, con su `updated_at` nuevo. Es lo
que pide el briefing: quien gestiona veinte incidencias seguidas no espera a la red en cada una.

**Tras cambiar el estado, la fila se queda aunque ya no cumpla el filtro.** Con el filtro
*Abierta*, pasar una a *En curso* no la hace desaparecer de golpe: quien la ha cambiado ve el
resultado y, si falla, el error. Sale de la lista en la siguiente carga.

**El 409 y el 404 se explican con palabras de la pantalla.** El mensaje de la API nombra los
estados con su valor interno (`'open'`), así que la fila muestra su propio texto: alguien ha
cambiado la incidencia mientras tanto, o ya no existe, y hay que recargar la lista.

**El resumen falla solo.** Resumen y lista piden sus datos por separado. Si `/summary` no
responde, en su sitio sale una línea de aviso con «Reintentar» y la lista funciona igual: quien
gestiona incidencias puede seguir trabajando sin los totales, pero no sin la lista.

**El resumen se actualiza con cada cambio de estado.** Cuando la API confirma un cambio, la lista
avisa al contenedor (`IncidentManager`) y el resumen se vuelve a pedir. Si no, el panel diría
«Abiertas: 5» al lado de la que se acaba de pasar a *En curso*. Al refrescar se siguen viendo los
números anteriores hasta que llegan los nuevos, sin parpadeo.

**El análisis del CSV se movió a `/incidents/analyze`.** `/incidents` es ahora el gestor, que es
lo que se usa cada día. El analizador sigue a un clic desde su cabecera. El cambio se adelantó de
la fase del panel de resumen a esta porque la lista necesitaba la ruta.

**La moneda no se elige: la fija el país.** El formulario no tiene campo de moneda. España
factura en EUR y EE. UU. en USD (BRIEFING), así que el formulario la deduce y la API rechaza una
combinación que no cuadre. Un campo que solo admite una respuesta correcta es un error esperando
a pasar.

**El aviso de renovación se calcula en hora local.** `contract_renewal_date` llega como
`YYYY-MM-DD`. `new Date("2026-12-01")` lo interpreta como medianoche UTC, que en Miami es el día
anterior, así que [`lib/suppliers.ts`](./lib/suppliers.ts) construye la fecha con año, mes y día.
Los proveedores del seed renuevan todos en 2025: para ver el aviso hay que dar de alta uno con
la fecha a menos de 60 días.

**Los errores de Pydantic se traducen, no se muestran.** Los mensajes que genera Pydantic llegan
en inglés (`Input should be greater than 0`). El formulario muestra un texto en español por cada
campo rechazado. Las reglas propias de la API ya están en español: `lib/api.ts` solo les quita
el prefijo `Value error, ` que añade Pydantic.

**Sin borrado de proveedores en la interfaz.** El enunciado no lo pide y suspender ya cubre el
caso de uso: el proveedor deja de usarse, pero su historial sigue ahí. La API sí tiene
`DELETE /suppliers/{id}`, y rechaza con 409 borrar uno suspendido.

**La edición por fila no recarga la lista.** Los `PATCH` devuelven el proveedor completo y
`useSuppliers` sustituye esa fila. Ni la tarifa ni el estado cambian el país o las categorías,
así que la fila sigue cumpliendo el filtro activo.

**El token, en `localStorage`, y la guardia, en el navegador.** Lo pide el enunciado de AUTH-02,
sin *middleware* de Next. El servidor no puede leer `localStorage`, así que ninguna página pide
datos desde el servidor: `AuthGuard` oculta la vista si no hay sesión, `lib/api.ts` no deja salir
peticiones sin ella y la API exige el token en cada una, que es el candado de verdad. El riesgo de
`localStorage` es el XSS: por eso el token dura 30 minutos y `dangerouslySetInnerHTML` solo se usa
en `InlineScript`, con un texto fijo del código, nunca con datos. El razonamiento completo está en
[`techContext.md`](../../memory-bank/techContext.md).

**Los formularios no navegan: navega la sesión.** Entrar guarda el token y cerrar sesión lo
borra, nada más. Las guardias ven el cambio y deciden adónde ir. Así, cerrar sesión aquí, en otra
pestaña, por caducidad o por un `401` acaba siempre en `/login`, por el mismo camino.

**`?next=` solo admite rutas propias.** `lib/auth-routes.ts` descarta cualquier otro origen. Un
enlace `/login?next=https://otro-sitio` no saca a nadie fuera del backoffice tras entrar.

**El perfil envía solo lo que cambia.** `PUT /profiles/me` deja como está lo que no llega y borra
lo que llega a `null`. Si no hay cambios, no se llama a la API.

**El login no dice qué ha fallado.** La API da el mismo `401` para un email desconocido y una
contraseña mala, y el formulario lo respeta: decir «ese email no existe» enseñaría qué cuentas
hay.

**«Olvidé la contraseña» tampoco lo dice.** El mensaje tras pedir el enlace es una constante del
frontend, literal del ticket AUTH-03, igual con cuenta o sin ella. Lo único que se muestra como
error es lo que no depende de la cuenta (sin conexión, API caída): ahí decir «recibirás un
enlace» sería mentir.

**El token del enlace no sale de la página.** `/reset-password` lleva `referrer: no-referrer`,
para que ninguna petición a otro sitio reciba la URL con el token en la cabecera `Referer`. Al
acabar se navega con `router.replace`, así «atrás» no vuelve a la URL del token. El token se lee
en el navegador con `useSyncExternalStore`, como `?reason=` en `/login`: la página sigue siendo
estática y no necesita `<Suspense>`.

**Las pantallas de recuperación son solo sin sesión.** Con sesión, `GuestGuard` lleva al panel:
quien ha entrado cambia la contraseña desde su cuenta, sabiendo la actual.

**Lo que solo aparece tras una acción se descarga entonces.** El informe del CSV y el formulario de
tarifa van con `React.lazy`. Cuánto ahorran, y por qué no `next/dynamic`, en
[`CACHING_REPORT.md`](../../CACHING_REPORT.md).

### Inventario

**`lib/inventory.ts` reúne las rutas, pero no tiene `fetch`.** El enunciado pide un módulo que
centralice las llamadas a `/inventory`, y ese es `lib/inventory.ts`. Por debajo usa
`nexovaRequest()` de `lib/api.ts`, que sigue siendo la única puerta a la API: de ahí hereda el
token en `Authorization: Bearer`, el texto legible de cualquier `4xx` o `5xx` y el cierre de
sesión ante un `401`, sin repetirlos.

**Rutas sin `/backoffice/` delante.** El enunciado escribe `/backoffice/inventory/products`, pero
el backoffice ya es su propia aplicación: sus rutas empiezan en `/`. Quedan en
`/inventory/products`, `/inventory/orders/inbound`, `/inventory/orders/outbound` e
`/inventory/orders`.

**Las palabras son las del ticket NXV-0201.** «Activo», «entrada de activos», «salida de
activos», «asignación» y «consumo» salen del ticket. Las categorías solo vienen en inglés:
«Hardware», «Periféricos», «Material de oficina» y «Material de formación» las aprobó Diego.

**El activo se elige por nombre, con su SKU y su oficina.** Hay dos «Portátil 14" Business», uno
por oficina, y son activos distintos con su propio stock.

**La oficina de la orden no se pregunta.** Es la del activo: la API rechaza con un `400` una orden
en otra oficina (decisión del backend, opción A). El formulario la toma del activo y la enseña.

**El stock de la salida se pide al elegir el activo**, con `GET /inventory/products/{id}`, y no se
reutiliza el de la lista, que puede tener minutos. Si se cambia de activo antes de que llegue la
respuesta, la vieja se descarta: nunca se ve el stock de otro activo.

**El aviso de stock no bloquea el envío.** Es una salvaguarda de UX: el stock puede haber cambiado
desde que se consultó y la regla la aplica la API. Su `400` sale junto a la cantidad, con el
mensaje literal del ticket (en inglés, como lo fija), y el stock mostrado se refresca.

**El historial es de solo lectura.** El stock es la suma de las órdenes: una orden errónea se
corrige con otra que la compense, como en un extracto bancario, no editándola.

**Color con texto.** El nivel de stock y el tipo de orden se leen también en texto («Sin stock»,
«↓ Entrada»), para quien no distingue el rojo del verde.

## Posibles mejoras

**Avisar de que el enlace está gastado al abrirlo, no al enviar.** Hoy `/reset-password` pide la
contraseña nueva aunque el enlace ya se haya usado o haya caducado, y el error sale al pulsar
«Guardar». Probado con un email real en la fase 8: funciona, pero hace escribir dos veces una
contraseña para nada. Avisar al abrir tiene tres costes, y por eso no entra en AUTH-03:

- **Una ruta más en la API** (por ejemplo, `GET /auth/reset-password/{token}`) solo para
  consultar si el enlace vale.
- **Que no delate nada.** Tendría que responder lo mismo para un enlace inventado, caducado o
  usado, y sin decir de qué cuenta es. Si no, cualquiera podría probar tokens para averiguar qué
  enlaces existen.
- **Que la consulta no gaste el enlace.** Algunos filtros de correo (Microsoft Safe Links, por
  ejemplo) abren los enlaces antes que la persona. La consulta tiene que ser de solo lectura, como
  hoy lo es abrir la página.
