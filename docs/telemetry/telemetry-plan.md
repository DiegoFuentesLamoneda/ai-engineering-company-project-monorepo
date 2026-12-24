# Plan de telemetría de Nexova

Qué eventos va a emitir la plataforma interna de Nexova, para qué sirve cada uno y dónde se capturan. Es el documento de diseño: quien lo implemente debería poder hacerlo sin preguntar. Lo que emite el backoffice ya está instrumentado (qué archivo captura cada evento, en [su README](../../uis/backoffice/README.md#telemetría-qué-se-captura-y-dónde)); lo que emite la API, todavía no.

| | |
| --- | --- |
| **Fuente del encargo** | [`docs/contexts/06a-telemetry.es.md`](../contexts/06a-telemetry.es.md), en adelante «el BRIEFING» |
| **Alcance** | La API ([`services/api`](../../services/api/)) y el backoffice ([`uis/backoffice`](../../uis/backoffice/)). La web pública queda fuera |
| **Quién usa los datos** | Elena Vargas (panel de Formación), Laura Mendoza (informe semanal), Patricia Solís (permisos y capacitación), Sergio Molina (operación de la plataforma) |
| **Tamaño** | 28 eventos: 5 obligatorios y 23 oportunidades identificadas |

**Regla de admisión.** Un evento entra solo si completa esta frase: «Capturamos *evento* porque necesitamos saber *hipótesis*, lo que nos permite tomar la decisión *decisión*». Los que no la completan están en [Ideas descartadas](#ideas-descartadas).

---

## 1. Del vocabulario del BRIEFING al código

El BRIEFING habla de material de formación. El inventario que existe se construyó con otro ticket (NXV-0201) y usa otros nombres. **En los eventos manda el BRIEFING**; esta tabla dice de dónde sale cada valor.

| En el evento (BRIEFING) | En el código | Traducción |
| --- | --- | --- |
| `Product` · `product_id` | `Asset` · `Asset.id` | Directa |
| `InboundOrder` | `AssetEntry` | Directa |
| `OutboundOrder` | `AssetExit` | Directa |
| `office`: `valencia`, `miami` | `"Valencia"`, `"Miami"` | Pasar a minúsculas |
| `currency`: `EUR`, `USD` | No se guarda en el inventario | Se deduce de la oficina: Valencia `EUR`, Miami `USD`. Nunca se convierte |
| `product_category`: `training_kit`, `certification`, `onboarding_equipment` | `category`: `hardware`, `peripherals`, `office_supplies`, `training_materials` | No se puede deducir: `training_materials` puede ser un kit o un certificado. Lo guarda `Asset.product_category` (R1) |
| `programme_id` | `Asset.programme_id` (R2) | Directa. Los equipos de incorporación llevan `onboarding` (decisión de Diego, 24/12/2026) |
| Costo unitario | `AssetEntry.unit_cost` (R4) | Directa |
| Mínimo configurado | `Asset.min_stock` (R3). La interfaz sigue pintando «stock bajo» con una constante, `LOW_STOCK_MAX = 5` en [`inventory.ts`](../../uis/backoffice/lib/inventory.ts) | Directa |

### Requisitos previos

Sin estos cuatro datos no se pueden emitir completas las métricas obligatorias. Son cambios del modelo de inventario: van **antes** de instrumentar y no forman parte de este plan. Los cuatro cambios están aprobados (24/12/2026) y hechos en el código; en Supabase entran con [`services/api/sql/`](../../services/api/sql/).

| # | Cambio | Qué bloquea si no se hace |
| --- | --- | --- |
| R1 | `Asset.product_category`, con los tres valores del BRIEFING. La `category` actual se conserva. Vacío en el material de oficina | Agrupar por tipo de material |
| R2 | `Asset.programme_id` | Todo el análisis por programa, que es la pregunta de Elena |
| R3 | `Asset.min_stock`, con 6 como valor inicial: equivale al «stock bajo» que la interfaz enseña hoy (de 1 a 5 unidades) | `stock_threshold_triggered` |
| R4 | `AssetEntry.unit_cost`, en la moneda de la oficina | `kit_cost_variance_detected` y el gasto por programa |

---

## 2. Mapa del flujo de inventario

Desde que alguien entra hasta que completa una orden. Cada número es un punto de instrumentación.

```mermaid
flowchart TD
    L[Login] -->|"① login_succeeded / login_failed"| N[Sección Inventario]
    N -->|"② page_viewed"| F[Formulario de entrada o de salida]
    F -->|"③ form_started"| V{¿Campos válidos?}
    V -->|"no: ④ order_validation_failed"| F
    F -.->|"⑤ form_abandoned"| X[Se va sin terminar]
    V -->|sí| R{¿La API acepta la orden?}
    R -->|"no: ⑥ order_rejected"| F
    R -->|"entrada: ⑦ inbound_order_created"| C{¿Costo fuera de lo habitual?}
    C -->|"sí: ⑧ kit_cost_variance_detected"| E[Orden completada]
    C -->|no| E
    R -->|"salida: ⑨ outbound_order_created"| M{¿Cruza el mínimo?}
    M -->|"sí: ⑩ stock_threshold_triggered"| E
    M -->|no| E
    D[Petición que intenta fijar el stock] -->|"⑪ direct_stock_edit_rejected"| Z[Rechazada]
```

| Punto | Dónde se captura |
| --- | --- |
| ① | `login()` en [`api.ts`](../../uis/backoffice/lib/api.ts), con la respuesta de la API |
| ② ③ ⑤ | Backoffice: cambio de ruta y formularios [`AssetEntryForm.tsx`](../../uis/backoffice/components/AssetEntryForm.tsx) y [`useAssetExitForm.ts`](../../uis/backoffice/hooks/useAssetExitForm.ts) |
| ④ | En los dos sitios. El formulario frena el envío antes de llamar a la API, así que esos fallos el servidor nunca los ve; los 422 de quien llama a la API directamente solo los ve el servidor |
| ⑥ ⑦ ⑧ ⑨ ⑩ | `register_entry` y `register_exit` en [`inventory/service.py`](../../services/api/app/domains/inventory/service.py). Los de éxito se emiten **después** del `commit`: una orden que no se guardó no ha ocurrido |
| ⑪ | Ver el apartado siguiente |

### Cómo se detecta un intento de editar el stock

El stock no es una columna: se calcula sumando entradas y restando salidas. Aun así se puede intentar fijarlo, y la API lo rechaza por dos vías. Comprobado contra la API en memoria el 24/12/2026:

| Intento | Con sesión | Sin sesión |
| --- | --- | --- |
| `POST` a `/inventory/products` o a `/inventory/orders/*` con `current_stock` en el cuerpo | 422 `extra_forbidden` | 401 |
| `PUT` o `PATCH` a `/inventory/products/{id}` | 405 | 405 |

- **El 405 llega antes de comprobar la sesión.** El evento debe leer el token por su cuenta y, si no hay o no vale, emitirse con `userId` nulo.
- **Un 405 solo cuenta si el cuerpo trae `current_stock`.** Un `PATCH` que cambia el nombre de un producto no es un intento de editar el stock.
- **El backoffice no ofrece ninguna forma de editar el stock**, así que hoy el evento solo verá llamadas directas a la API. Un cero significa «nadie lo intenta por la API», no «nadie querría hacerlo».

---

## 3. Catálogo de eventos

**Tipo:** *Obligatorio* si lo exige el BRIEFING; *Oportunidad* si lo hemos identificado nosotros.

### 3.1 Negocio e inventario — 12 eventos

| # | Evento | Tipo | Cuándo ocurre |
| --- | --- | --- | --- |
| 1 | `inbound_order_created` | **Obligatorio** | Llega un nuevo lote de material desde un proveedor y la orden se guarda |
| 2 | `outbound_order_created` | **Obligatorio** | Se entrega un kit o certificado y la orden se guarda |
| 3 | `stock_threshold_triggered` | **Obligatorio** | Una salida deja el stock por debajo del mínimo configurado, y antes no lo estaba |
| 4 | `direct_stock_edit_rejected` | **Obligatorio** | La API rechaza un intento de fijar el stock fuera de una orden |
| 5 | `kit_cost_variance_detected` | **Obligatorio** | El costo unitario de una entrada se aparta más de un 10 % del histórico del mismo material y proveedor |
| 6 | `order_validation_failed` | Oportunidad | Una orden no se registra porque algún campo no es válido |
| 7 | `order_rejected` | Oportunidad | Los campos son válidos, pero una regla de negocio impide la orden: stock insuficiente, oficina equivocada o producto inexistente |
| 8 | `product_created` | Oportunidad | Se da de alta un producto en el inventario |
| 9 | `supplier_rate_updated` | Oportunidad | Se cambia la tarifa mensual de un proveedor del directorio |
| 10 | `incident_file_analyzed` | Oportunidad | El analizador termina de procesar un CSV de incidencias |
| 11 | `incident_file_rejected` | Oportunidad | El analizador rechaza el archivo |
| 12 | `incident_status_changed` | Oportunidad | Una incidencia del gestor pasa de un estado a otro |

1. Capturamos `inbound_order_created` porque necesitamos saber cuánto material se produce o compra, para qué programa y con qué costo, lo que nos permite tomar la decisión de planificar la producción de material según la demanda esperada de matrículas (Elena).
2. Capturamos `outbound_order_created` porque necesitamos saber qué programas consumen más material y a qué ritmo, lo que nos permite tomar la decisión de anticipar la reposición antes de una ola grande de matrículas (Elena).
3. Capturamos `stock_threshold_triggered` porque necesitamos saber con qué frecuencia un programa se queda sin material disponible, lo que nos permite tomar la decisión de ajustar el umbral mínimo o acelerar la reimpresión de ese material.
4. Capturamos `direct_stock_edit_rejected` porque necesitamos saber si el personal intenta saltarse el control de trazabilidad del material, lo que nos permite tomar la decisión de reforzar capacitación o permisos en la oficina donde ocurre con más frecuencia (Patricia).
5. Capturamos `kit_cost_variance_detected` porque necesitamos saber cuándo un proveedor sube precios de forma anómala, lo que nos permite tomar la decisión de alertar a Elena y a Laura para renegociar o buscar un proveedor alterno.
6. Capturamos `order_validation_failed` porque necesitamos saber qué productos y qué campos acumulan más errores al registrar órdenes, lo que nos permite tomar la decisión de rediseñar ese campo o corregir la ficha de ese producto.
7. Capturamos `order_rejected` porque necesitamos saber cuánta demanda no se pudo atender por falta de material, lo que nos permite tomar la decisión de subir el mínimo de ese producto o traspasar material entre oficinas.
8. Capturamos `product_created` porque necesitamos saber con qué frecuencia se dan altas, que hoy solo se pueden hacer desde la documentación de la API, lo que nos permite tomar la decisión de construir o no una pantalla de alta en el backoffice.
9. Capturamos `supplier_rate_updated` porque necesitamos saber cuánto y cada cuánto suben las tarifas, un historial que hoy se pierde porque cada cambio sobrescribe el anterior, lo que nos permite tomar la decisión de renegociar o sustituir a ese proveedor.
10. Capturamos `incident_file_analyzed` porque necesitamos saber si Soporte usa el analizador y qué proporción de filas llega con errores, lo que nos permite tomar la decisión de corregir la exportación de origen o retirar la herramienta (Roberto Díaz).
11. Capturamos `incident_file_rejected` porque necesitamos saber por qué motivo se rechazan archivos (tipo, tamaño o contenido), lo que nos permite tomar la decisión de cambiar el límite de tamaño o las instrucciones de la pantalla.
12. Capturamos `incident_status_changed` porque necesitamos saber cuánto pasa una incidencia en cada estado, algo que hoy se pierde porque solo se guarda el último cambio, lo que nos permite tomar la decisión de qué categoría y qué sede reforzar para resolver antes (Sergio Molina pidió medir los tiempos de resolución).

### 3.2 Autenticación — 5 eventos

| # | Evento | Tipo | Cuándo ocurre |
| --- | --- | --- | --- |
| 13 | `login_succeeded` | Oportunidad | Alguien entra en el backoffice |
| 14 | `login_failed` | Oportunidad | Un intento de entrar no abre la sesión |
| 15 | `session_expired` | Oportunidad | La sesión termina sin que la persona la cierre |
| 16 | `access_denied` | Oportunidad | Alguien con sesión pide algo que su rol no permite (403) |
| 17 | `password_reset_requested` | Oportunidad | Se pide un enlace para restablecer la contraseña |

13. Capturamos `login_succeeded` porque necesitamos saber cuántas personas entran cada día y qué parte de los intentos falla, lo que nos permite tomar la decisión de priorizar la formación en la herramienta donde no se está adoptando.
14. Capturamos `login_failed` porque necesitamos saber si no se entra por las credenciales o porque la plataforma no responde, y si los fallos se disparan, lo que nos permite tomar la decisión de limitar los intentos de login, que hoy no tienen límite, o de atender la caída.
15. Capturamos `session_expired` porque necesitamos saber cuántas veces los 30 minutos de sesión cortan a alguien a mitad de una tarea, lo que nos permite tomar la decisión de alargar la sesión o renovarla en segundo plano.
16. Capturamos `access_denied` porque necesitamos saber si alguien intenta acceder a cuentas ajenas o si a un rol le falta un permiso legítimo, lo que nos permite tomar la decisión de investigar la cuenta o corregir el rol.
17. Capturamos `password_reset_requested` porque necesitamos saber cuántas peticiones no terminan en un correo enviado y por qué, lo que nos permite tomar la decisión de revisar el servicio de correo o el límite de peticiones.

### 3.3 Rendimiento — 4 eventos

| # | Evento | Tipo | Cuándo ocurre |
| --- | --- | --- | --- |
| 18 | `api_latency_recorded` | Oportunidad | La API termina de responder una petición |
| 19 | `page_load_recorded` | Oportunidad | Una pantalla del backoffice carga desde cero |
| 20 | `cache_lookup_recorded` | Oportunidad | Se consulta una de las dos cachés de la API |
| 28 | `web_vital_recorded` | Oportunidad | El navegador da la medida de estabilidad (CLS) o de respuesta (INP) de una visita |

18. Capturamos `api_latency_recorded` porque necesitamos saber qué rutas superan un tiempo aceptable con uso real, lo que nos permite tomar la decisión de qué consulta optimizar primero.
19. Capturamos `page_load_recorded` porque necesitamos saber qué pantallas tardan más en los equipos reales del personal, lo que nos permite tomar la decisión de qué pantalla aligerar primero.
20. Capturamos `cache_lookup_recorded` porque necesitamos saber qué proporción de lecturas evita la base de datos, lo que nos permite tomar la decisión de ajustar o retirar los tiempos de caché actuales (60 s en el resumen de incidencias y 30 s en los productos).

28. Capturamos `web_vital_recorded` porque necesitamos saber en qué pantallas el contenido salta o tarda en responder a un clic, lo que nos permite tomar la decisión de qué pantalla corregir primero aunque cargue rápido.

El 28 se añadió al construir la captura. Lleva el último número para no cambiar los demás.

### 3.4 Errores — 3 eventos

| # | Evento | Tipo | Cuándo ocurre |
| --- | --- | --- | --- |
| 21 | `frontend_error_captured` | Oportunidad | El backoffice falla con un error que nadie ha gestionado |
| 22 | `api_error_recorded` | Oportunidad | La API responde con un 500 o un 503 |
| 23 | `api_request_failed` | Oportunidad | El navegador no consigue una respuesta utilizable: sin conexión o cuerpo ilegible |

21. Capturamos `frontend_error_captured` porque necesitamos saber qué pantallas se rompen, algo que hoy solo sabe quien lo sufre, lo que nos permite tomar la decisión de qué corregir primero o si revertir un despliegue.
22. Capturamos `api_error_recorded` porque necesitamos saber cuándo falla el servidor y si la causa es nuestra (500) o del almacenamiento (503), lo que nos permite tomar la decisión de revertir el despliegue o actuar sobre la base de datos.
23. Capturamos `api_request_failed` porque necesitamos saber cuántas peticiones no llegan al servidor, que por definición no puede registrarlas, lo que nos permite tomar la decisión de actuar sobre la red o el despliegue en vez de buscar el fallo en el código.

### 3.5 Navegación — 4 eventos

| # | Evento | Tipo | Cuándo ocurre |
| --- | --- | --- | --- |
| 24 | `page_viewed` | Oportunidad | Se abre una pantalla. Se guarda la plantilla de la ruta (`/candidates/[id]`), nunca el identificador |
| 25 | `form_started` | Oportunidad | Primer cambio en un campo de un formulario |
| 26 | `form_abandoned` | Oportunidad | Se sale de un formulario empezado sin haberlo completado |
| 27 | `list_filtered` | Oportunidad | Se aplica un filtro en un listado. Se guarda qué filtro, nunca el texto buscado |

24. Capturamos `page_viewed` porque necesitamos saber qué secciones visitan más los operadores y cuáles nadie abre, lo que nos permite tomar la decisión de reordenar el menú y elegir en qué sección invertir.
25. Capturamos `form_started` porque necesitamos saber cuántos formularios se empiezan, el total sin el cual un número de abandonos no dice nada, lo que nos permite tomar la decisión de qué formulario rediseñar según su tasa y no según su volumen.
26. Capturamos `form_abandoned` porque necesitamos saber en qué formulario se deja la tarea a medias y si fue por cambiar de pantalla, cerrar la pestaña o caducar la sesión, lo que nos permite tomar la decisión de simplificar el formulario o de guardar un borrador.
27. Capturamos `list_filtered` porque necesitamos saber qué filtros se usan de verdad, lo que nos permite tomar la decisión de dejar aplicado por defecto el más usado y retirar los que nadie toca.

---

## 4. Qué responde cada pregunta de dirección técnica

| Pregunta | Cómo se responde |
| --- | --- |
| ¿Cuántas órdenes de salida se crean por día? | Recuento diario de `outbound_order_created` |
| ¿Qué productos acumulan más errores de validación? | `order_validation_failed` agrupado por producto |
| ¿Hay usuarios intentando modificar stock directamente y siendo rechazados? | `direct_stock_edit_rejected` agrupado por usuario y oficina |
| ¿En qué momento del día se disparan más las alertas de stock mínimo? | `stock_threshold_triggered` por hora **local de su oficina**: Valencia y Miami no comparten horario |
| ¿Cuántos logins fallidos hay al día? | Recuento diario de `login_failed`, comparado con `login_succeeded` |
| ¿Qué secciones del backoffice visitan más los operadores? | `page_viewed` agrupado por sección |
| ¿Hay flujos que se abandonan a la mitad? | `form_abandoned` dividido entre `form_started`, por formulario |

---

## 5. El sobre de los eventos (Event Envelope)

Todos los eventos llevan estos ocho campos, siempre presentes. Lo que cambia de un evento a otro va dentro de `properties`.

| Campo | Tipo | Quién lo pone y cómo |
| --- | --- | --- |
| `eventId` | UUID v4 | Quien emite, al crear el evento. Un reenvío conserva el mismo, y así quien recibe descarta los repetidos |
| `timestamp` | ISO 8601, UTC, con milisegundos: `2027-01-11T09:00:00.000Z` | Quien emite. Es el momento en que ocurrió, no el del envío |
| `sessionId` | UUID v4 o nulo | El backoffice, al hacer login. Ver [Sesión](#sesión) |
| `userId` | UUID de la cuenta o nulo | Quien emite, a partir del token: la API en los suyos y el backoffice en los suyos. En `login_succeeded` es la cuenta que acaba de entrar. Ver [qué se puede creer de cada uno](#cómo-llegan-los-eventos-del-navegador) |
| `event_type` | `entidad_acción`, en inglés | Uno de los 28 nombres del catálogo |
| `schemaVersion` | `MAYOR.MENOR.PARCHE` | Versión del esquema de ese evento. Todos empiezan en `1.0.0` |
| `requestId` | UUID v4 o nulo | Ver [Correlación](#correlación) |
| `properties` | Objeto | Solo las propiedades de la lista de ese evento |

```json
{
  "eventId": "0b9d1c52-7a1e-4c3f-8d20-000000000002",
  "timestamp": "2027-01-11T09:01:00.000Z",
  "sessionId": "7c1f4a90-2b6d-4e8a-9f11-5a6b7c8d9e0f",
  "userId": "e4a1d7c3-58b2-4f6e-8a90-1b2c3d4e5f60",
  "event_type": "outbound_order_created",
  "schemaVersion": "1.0.0",
  "requestId": "c2d3e4f5-0617-4829-ba3c-4d5e6f708192",
  "properties": {
    "order_id": 18,
    "office": "valencia",
    "product_id": 7,
    "product_category": "training_kit",
    "programme_id": "ventas-b2b",
    "quantity": 5,
    "currency": "EUR",
    "exit_type": "allocation"
  }
}
```

**Por qué conviven `eventId` y `event_type`.** El encargo fija esos nombres literalmente. La regla es: los campos del sobre van como los escribe el encargo; todo lo de `properties`, en `snake_case`, como la API.

**Verbos.** El nombre termina siempre en participio (`_created`, `_rejected`, `_failed`, `_recorded`), porque un evento cuenta algo que ya pasó. `_rejected` es un «no» de una regla; `_failed`, algo que no llegó a funcionar o no era válido.

### Cómo llegan los eventos del navegador

El backoffice no escribe en el almacén de telemetría: envía sus eventos a `POST /telemetry/events`, una ruta de la API que hoy es un stub: valida el sobre y no guarda nada. La definitiva debe cumplir tres cosas:

- **Aceptar eventos sin sesión.** `page_viewed` ocurre también en la pantalla de login, y `session_expired` cuando el token ya no vale.
- **Tratar el `userId` del navegador como una pista, no como una prueba.** Lo escribe el backoffice y la ruta es pública, así que cualquiera podría enviar otro. Sirve para medir uso; para investigar un incidente valen los eventos que emite la API.
- **Validar cada evento** contra el esquema y rechazar solo el que falla, no el envío entero. El stub todavía rechaza el envío entero.

> **Cambios del 24/12/2026, al construir la captura.** Su enunciado contradice este plan en tres puntos, y Diego decidió que manda el enunciado:
>
> | Punto | El plan decía | Ahora |
> | --- | --- | --- |
> | Envío | Cada 30 s, y `fetch` con `keepalive` al cerrar | Cada 10 s, y `sendBeacon` al ocultar la página |
> | `userId` de los eventos del navegador | Lo pone la API | Lo pone el backoffice |
> | `sessionId` | Existe antes del login y se guarda en `localStorage` | Se crea al hacer login y se guarda en `sessionStorage` |
>
> Su parte adicional trajo otros tres cambios:
>
> | Punto | El plan decía | Ahora |
> | --- | --- | --- |
> | Eventos de login | Los emite la API, con el rol y con `account_hash` | Los emite el backoffice, sin ninguno de los dos. El rol es un dato de perfil y se cruza por `userId`; la clave de `account_hash` no puede estar en un navegador |
> | Motivos de `login_failed` | La causa real, que solo conoce la API | Lo que ve el navegador. El enunciado cita también `session_expired`: aquí es [un evento propio](#15-session_expired), porque una sesión que caduca no es un intento de entrar y falsearía la tasa de fallos |
> | Web Vitals | Solo LCP y TTFB, en `page_load_recorded` | Se añade FCP a ese evento, y CLS e INP en el nuevo `web_vital_recorded` |

### Sesión

El token no contiene un identificador de sesión, así que hay que crearlo:

- El backoffice genera un UUID aleatorio al hacer login y lo guarda en `sessionStorage`. **Cada pestaña tiene el suyo**: una pestaña abierta con la sesión ya iniciada genera otro.
- **Antes del login es nulo.** Un login fallido no se puede enlazar con el correcto que viene después.
- Se borra al cerrar la sesión. Con otro login u otra cuenta se genera uno nuevo; cambiar la contraseña lo conserva.
- Viaja a la API en la cabecera `X-Session-ID`. Una llamada hecha sin el backoffice no la trae, y el evento lleva nulo.
- **Nunca se deriva del token**: un identificador que permitiera reconstruirlo sería una credencial guardada en la base de telemetría.

### Correlación

- El backoffice genera un `requestId` por petición y lo envía en `X-Request-ID`. Si falta o no es un UUID, lo genera la API. La respuesta lo devuelve en la misma cabecera.
- Todos los eventos de una petición llevan el mismo: una salida que cruza el mínimo produce `outbound_order_created`, `stock_threshold_triggered` y `api_latency_recorded` con un único `requestId`.
- Es nulo cuando no hay petición (`page_viewed`, `form_abandoned`) y cuando la API llamada es la de candidaturas.
- La API debe escribirlo también en su log. Así se va del evento al detalle del error sin copiar ese detalle en la telemetría.

> **Las dos cabeceras van solo a la API de Nexova, nunca a la de candidaturas**, que es de un tercero. [`api.ts`](../../uis/backoffice/lib/api.ts) ya hace esa distinción con el token. Hay que añadirlas a `allow_headers` en [`main.py`](../../services/api/app/main.py), y `X-Request-ID` a `expose_headers`; si no, el navegador bloquea las peticiones.

### Versiones

| Cambio en un evento | Versión |
| --- | --- |
| Se corrige una descripción | `1.0.1` |
| Se añade una propiedad opcional o un valor a una lista | `1.1.0` |
| Se quita o renombra una propiedad, o cambia su tipo o significado | `2.0.0` |

Cada evento avanza por su cuenta. El esquema solo admite hoy `1.0.0`: al subir un evento de versión se actualiza en el mismo cambio.

---

## 6. Esquema de cada evento

La versión que valida una máquina es [`event-schemas.json`](./event-schemas.json), en JSON Schema draft-07. Incluye un ejemplo completo de cada evento.

Para comprobar un evento sirve cualquier validador de draft-07 con la comprobación de formatos activada. Los campos que empiezan por `x-` son documentación (hipótesis, decisión, datos personales, entrega) y no validan nada; en Ajv 8 hay que poner `strict: false` para que los admita.

### Reglas comunes

1. **Lista cerrada.** Lo que no está en la tabla del evento no se envía. Se aplica dos veces: quien emite construye `properties` campo a campo, nunca volcando un objeto entero, y quien recibe rechaza el evento que traiga una propiedad de más.
2. **Campos del BRIEFING.** `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency` van en todos los eventos sobre órdenes o intentos de editar el stock. Si uno no se conoce, viaja como nulo. `product_created` no lleva `quantity` ni `currency`, porque no mueve material.
3. **Propiedades opcionales.** Las marcadas «No» en *Obligatoria* se omiten cuando no hay valor; no se envían como nulo.
4. **Material de oficina.** Un producto sin `product_category` no es material de formación ni de incorporación: sus órdenes no emiten los eventos 1 a 7. Hay dos excepciones, porque la API no llega a leer la categoría: un 422 y un producto inexistente. Se emiten con categoría y programa nulos.
5. **La telemetría nunca rompe la operación.** Si emitir falla, la orden sigue adelante y el fallo se anota en el log.
6. **Valores con nombre propio en las tablas.** «Pantalla» es una de las 20 rutas del backoffice como plantilla (`/candidates/[id]`) o `not_found`. «Ruta de API» es la plantilla de FastAPI (`/inventory/products/{id}`) o `unmatched`.

### Cálculos que no deben interpretarse

| Evento | Regla exacta |
| --- | --- |
| `stock_threshold_triggered` | Se emite si `stock antes ≥ min_stock` y `stock después < min_stock`. Una segunda salida con el stock ya bajo no lo repite |
| `kit_cost_variance_detected` | Media simple de `unit_cost` de **todas** las entradas anteriores del mismo producto y proveedor, sin contar la actual. El proveedor se compara sin mayúsculas ni espacios sobrantes. `variance_pct = (unit_cost − media) / media × 100`. Se emite si su valor absoluto **supera** `threshold_pct`; un 10 % exacto no. Sin entradas anteriores no se emite |
| `direct_stock_edit_rejected` | Se emite en los dos casos de la [sección 2](#cómo-se-detecta-un-intento-de-editar-el-stock), y solo si el cuerpo trae `current_stock`. Con el identificador del producto se consultan oficina, categoría y programa; si no existe, van nulos. Sustituye a `order_validation_failed`, no se suma |
| `login_failed` | `invalid_credentials`: la API responde 401. `network_error`: no hay respuesta. `server_error`: cualquier otra respuesta que no abre la sesión. No distingue cuenta inexistente de contraseña equivocada, porque la API tampoco se lo dice a la persona |
| `web_vital_recorded` | El navegador puede corregir una medida ya enviada, por ejemplo al volver a la pestaña. Dos eventos con el mismo `metric_id` son la misma medida: vale el último. `route` es la pantalla donde ocurrió, no la que se ve al enviarla; un CLS suma varios saltos, y cuenta la del mayor |
| `session_expired` | Lo emite solo la pestaña que borra el token. Las demás ven que ya no está y callan |

Códigos de `order_validation_failed.errors`, que son los mismos para el formulario y para la API:

| `code` | Cuándo |
| --- | --- |
| `missing` | Campo vacío o ausente. Incluye la falta de `assigned_to` en una asignación |
| `out_of_range` | Número por debajo del mínimo, como una cantidad de 0. También una cantidad que el formulario frena por superar el stock |
| `too_long` | Texto por encima del máximo |
| `unexpected` | Campo que no existe o que no toca, como `assigned_to` en un consumo. Si es desconocido, `field` vale `other` |
| `invalid` | Cualquier otro caso: tipo equivocado o valor fuera de la lista |

### Datos personales: cómo se tratan

| Dato | Tratamiento |
| --- | --- |
| Identidad de quien usa la plataforma | `userId`, el UUID de la cuenta. **Sigue siendo un dato personal** (seudónimo): se puede enlazar con la persona desde la base de cuentas |
| Email y contraseña en un login fallido | No salen, ni cifrados. Solo constan el motivo y la pantalla |
| `assigned_to`, `supplier`, títulos, descripciones, notas, nombre de archivo | No salen |
| Texto de un buscador | No sale. Solo consta que se buscó |
| Mensaje y traza de un error | No salen. Se agrupa por `fingerprint`, y el detalle del servidor sigue en el log |
| Rutas con identificadores o tokens | Se envía la plantilla, sin parámetros |
| IP y navegador | No se capturan |
| Contraseñas y tokens | No se leen en ningún punto de la telemetría |

**Eventos sin `userId` por diseño.** `session_expired` ocurre cuando el token ya no vale, y el backoffice no atribuye nada a un token caducado. La persona se recupera por `sessionId`, que comparte con los eventos anteriores de esa pestaña. Por eso se captura antes de borrar el token.

### Negocio e inventario

#### 1. `inbound_order_created`

Una entrada de material se ha guardado. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_id` | entero ≥ 1 | Sí | `id` de la orden en su tabla. Permite abrirla para ver el resto |
| `office` | `valencia`, `miami` | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` | Sí | Tipo de material (R1) |
| `programme_id` | texto | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 | Sí | Unidades de la orden |
| `currency` | `EUR`, `USD` | Sí | Moneda de la oficina. Sin conversión |
| `unit_cost` | número > 0 | Sí | Costo por unidad en `currency`, con dos decimales como mucho (R4) |

**Datos personales o sensibles:** No. `supplier` es texto libre y puede llevar el nombre de un contacto: no se envía. Se llega a él por `order_id`. El costo no es personal, pero es confidencial.

**Entrega:** batch, sin pérdida.

#### 2. `outbound_order_created`

Una salida de material se ha guardado. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_id` | entero ≥ 1 | Sí | `id` de la orden en su tabla. Permite abrirla para ver el resto |
| `office` | `valencia`, `miami` | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` | Sí | Tipo de material (R1) |
| `programme_id` | texto | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 | Sí | Unidades de la orden |
| `currency` | `EUR`, `USD` | Sí | Moneda de la oficina. Sin conversión |
| `exit_type` | `allocation`, `consumption` | Sí | Asignado a alguien o consumido |

**Datos personales o sensibles:** Sí en el origen: `assigned_to` es el nombre de quien recibe el material. No se envía, ni siquiera cifrado.

**Entrega:** batch, sin pérdida.

#### 3. `stock_threshold_triggered`

Una salida ha dejado el stock por debajo del mínimo, y antes de ella no lo estaba. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_id` | entero ≥ 1 | Sí | `id` de la orden en su tabla. Permite abrirla para ver el resto |
| `office` | `valencia`, `miami` | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` | Sí | Tipo de material (R1) |
| `programme_id` | texto | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 | Sí | Unidades de la salida que cruzó el mínimo |
| `currency` | `EUR`, `USD` | Sí | Moneda de la oficina. Sin conversión |
| `stock_after` | entero ≥ 0 | Sí | Stock tras la salida |
| `min_stock` | entero ≥ 1 | Sí | Mínimo configurado en ese momento (R3) |

**Datos personales o sensibles:** No.

**Entrega:** stream, sin pérdida.

#### 4. `direct_stock_edit_rejected`

La API ha rechazado un intento de fijar el stock fuera de una orden. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `office` | `valencia`, `miami` o nulo | Sí | Oficina del producto, si se puede saber |
| `product_id` | entero ≥ 1 o nulo | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` o nulo | Sí | Tipo de material (R1) |
| `programme_id` | texto o nulo | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero o nulo | Sí | Valor de stock que se intentó fijar. Nulo si no era un entero |
| `currency` | `EUR`, `USD` o nulo | Sí | Moneda de la oficina. Sin conversión |
| `method` | `POST`, `PUT`, `PATCH` | Sí | Método de la petición |
| `route` | ruta de API | Sí | Plantilla de la ruta |
| `status_code` | `405`, `422` | Sí | Código con el que se rechazó |

**Datos personales o sensibles:** El cuerpo de la petición puede traer cualquier cosa: solo se leen `current_stock`, `office` y `asset_id`.

**Entrega:** batch, sin pérdida.

#### 5. `kit_cost_variance_detected`

El costo unitario de una entrada se aparta más del umbral respecto al histórico del mismo material y proveedor. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_id` | entero ≥ 1 | Sí | `id` de la orden en su tabla. Permite abrirla para ver el resto |
| `office` | `valencia`, `miami` | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` | Sí | Tipo de material (R1) |
| `programme_id` | texto | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 | Sí | Unidades de la orden |
| `currency` | `EUR`, `USD` | Sí | Moneda de la oficina. Sin conversión |
| `unit_cost` | número > 0 | Sí | Costo por unidad en `currency`, con dos decimales como mucho (R4) |
| `baseline_unit_cost` | número > 0 | Sí | Media histórica con la que se compara |
| `variance_pct` | número | Sí | Desviación en %, con un decimal. Positiva si sube, negativa si baja |
| `threshold_pct` | número > 0 | Sí | Umbral aplicado. Empieza en 10 |
| `baseline_orders` | entero ≥ 1 | Sí | Cuántas entradas previas forman la media. Con una o dos, tomar el aviso con cautela |

**Datos personales o sensibles:** No. El proveedor se consulta por `order_id`, igual que en `inbound_order_created`.

**Entrega:** stream, sin pérdida.

#### 6. `order_validation_failed`

Un envío de orden no ha pasado la validación. Un evento por intento, no por campo. **Lo emite:** el backoffice, tanto si lo frena el formulario como si lo rechaza la API. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_type` | `inbound`, `outbound` | Sí | Entrada o salida |
| `source` | `client`, `api` | Sí | Quién lo frenó. `client`: el formulario, sin llamar a la API |
| `office` | `valencia`, `miami` o nulo | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 o nulo | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` o nulo | Sí | Tipo de material (R1) |
| `programme_id` | texto o nulo | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 o nulo | Sí | Unidades de la orden. Nulo si el valor no era un entero de 1 o más: el motivo va en `errors` |
| `currency` | `EUR`, `USD` o nulo | Sí | Moneda de la oficina. Sin conversión |
| `errors` | lista | Sí | Lista de `{field, code}`. Nunca el valor escrito |

**Datos personales o sensibles:** Sí en el origen: `assigned_to` y `supplier`. Se envía qué campo falló y por qué, nunca su contenido.

**Entrega:** batch.

#### 7. `order_rejected`

La orden era válida, pero una regla de negocio la ha impedido. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `order_type` | `inbound`, `outbound` | Sí | Entrada o salida |
| `reason` | `insufficient_stock`, `office_mismatch`, `product_not_found` | Sí | Regla que la impidió |
| `office` | `valencia`, `miami` | Sí | Oficina de la orden, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` o nulo | Sí | Tipo de material (R1) |
| `programme_id` | texto o nulo | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b` |
| `quantity` | entero ≥ 1 | Sí | Unidades pedidas |
| `currency` | `EUR`, `USD` | Sí | Moneda de la oficina. Sin conversión |
| `available_stock` | entero ≥ 0 | No | Stock disponible. Solo con `insufficient_stock` |

**Datos personales o sensibles:** No. `assigned_to` y `supplier` no se envían.

**Entrega:** batch.

#### 8. `product_created`

Se ha dado de alta un producto. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `office` | `valencia`, `miami` | Sí | Oficina del producto, en minúsculas |
| `product_id` | entero ≥ 1 | Sí | `Asset.id` |
| `product_category` | `training_kit`, `certification`, `onboarding_equipment` o nulo | Sí | Tipo de material (R1). Nulo en material sin categoría del BRIEFING |
| `programme_id` | texto o nulo | Sí | Programa o área del material (R2), por ejemplo `ventas-b2b`. Nulo en material sin categoría del BRIEFING |

**Datos personales o sensibles:** No. El nombre y el SKU no se envían: se consultan por `product_id`.

**Entrega:** batch.

#### 9. `supplier_rate_updated`

Ha cambiado la tarifa mensual de un proveedor. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `supplier_id` | entero ≥ 1 | Sí | `id` del directorio de proveedores |
| `supplier_category` | `job_boards`, `ats_software`, `assessment_tools`, `training_platforms`, `payroll_and_hr_software`, `video_interview`, `background_check`, `office_and_facilities`, `it_and_software_licenses` | Sí | Categoría del directorio |
| `currency` | `EUR`, `USD` | Sí | Moneda de la tarifa |
| `previous_rate` | número ≥ 0 | Sí | Tarifa anterior |
| `new_rate` | número ≥ 0 | Sí | Tarifa nueva |

**Datos personales o sensibles:** No. Las tarifas son confidenciales: mismo acceso restringido que los costos.

**Entrega:** batch, sin pérdida.

#### 10. `incident_file_analyzed`

El analizador ha procesado un CSV. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `total_records` | entero ≥ 0 | Sí | Filas leídas |
| `valid_records` | entero ≥ 0 | Sí | Filas válidas |
| `invalid_records` | entero ≥ 0 | Sí | Filas con errores |
| `file_size_bytes` | entero ≥ 0 | Sí | Tamaño del archivo |

**Datos personales o sensibles:** Sí en el origen: el CSV contiene datos de clientes y el nombre del archivo es texto libre. Solo salen los recuentos.

**Entrega:** batch.

#### 11. `incident_file_rejected`

El analizador ha rechazado el archivo. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `reason` | `unsupported_type`, `invalid_encoding`, `too_large`, `invalid_content` | Sí | Motivo. `invalid_content`: vacío, solo cabecera o faltan columnas |
| `file_size_bytes` | entero ≥ 0 | No | Tamaño, si se conoce |

**Datos personales o sensibles:** El nombre del archivo no se envía.

**Entrega:** batch.

#### 12. `incident_status_changed`

Una incidencia ha pasado de un estado a otro. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `incident_id` | UUID | Sí | `id` de la incidencia |
| `category` | `technical_failure`, `process_error`, `client_complaint`, `candidate_issue`, `staff_issue`, `sla_breach`, `data_quality`, `other` | Sí | Categoría |
| `branch` | `central`, `valencia_operations`, `miami_office`, `remote` | Sí | Sede. No es `office`: tiene cuatro valores |
| `from_status` | `open`, `in_progress` | Sí | Estado anterior |
| `to_status` | `in_progress`, `resolved`, `discarded` | Sí | Estado nuevo |
| `seconds_in_previous_status` | entero ≥ 0 | Sí | Tiempo en el estado anterior: ahora menos el `updated_at` previo |

**Datos personales o sensibles:** Sí en el origen: título y descripción son texto libre sobre personas. No se envían.

**Entrega:** batch, sin pérdida.

### Autenticación

#### 13. `login_succeeded`

Alguien ha entrado: la API ha aceptado las credenciales y la sesión está abierta. **Lo emite:** el backoffice. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `route` | pantalla | Sí | `/login`, o `/register` si es la entrada automática tras crear la cuenta |

**Datos personales o sensibles:** Ni el email ni el rol se envían: basta `userId`.

**Entrega:** batch.

#### 14. `login_failed`

Un intento de entrar no ha abierto la sesión. **Lo emite:** el backoffice. **`userId`:** siempre nulo.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `reason` | `invalid_credentials`, `network_error`, `server_error` | Sí | Por qué no se ha podido entrar |
| `route` | pantalla | Sí | `/login` o `/register` |

**Datos personales o sensibles:** Sí en el origen: el email y la contraseña. No se envía ninguno, ni transformado.

**Entrega:** stream.

#### 15. `session_expired`

La sesión ha terminado sin que la persona la cerrara. **Lo emite:** el backoffice. **`userId`:** siempre nulo.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `trigger` | `token_expired`, `rejected_by_api` | Sí | Temporizador del token o 401 de la API |
| `route` | pantalla | Sí | Pantalla en la que estaba |
| `had_open_form` | booleano | Sí | Si había un formulario empezado |

**Datos personales o sensibles:** No. El token no se envía.

**Entrega:** batch.

#### 16. `access_denied`

Una cuenta con sesión ha recibido un 403. **Lo emite:** la API. **`userId`:** siempre.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `method` | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Sí | Método |
| `route` | ruta de API | Sí | Plantilla de la ruta, sin identificadores |
| `role` | `admin`, `manager`, `user` | Sí | Rol de quien lo intentó |

**Datos personales o sensibles:** La ruta real lleva el identificador de otra cuenta: se envía la plantilla.

**Entrega:** stream.

#### 17. `password_reset_requested`

Alguien ha pedido un enlace de restablecimiento. **Lo emite:** la API. **`userId`:** siempre nulo.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `outcome` | `sent`, `not_sent` | Sí | Si se envió el correo |
| `reason` | `unknown_account`, `inactive_account`, `rate_limited`, `delivery_failed` | No | Motivo. Obligatoria con `not_sent`, prohibida con `sent` |

**Datos personales o sensibles:** El email y el enlace no se envían.

**Entrega:** stream.

### Rendimiento

#### 18. `api_latency_recorded`

La API ha terminado de responder una petición. **Lo emite:** la API. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `method` | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Sí | Método |
| `route` | ruta de API | Sí | Plantilla de la ruta; `unmatched` si no existe |
| `status_code` | entero de 100 a 599 | Sí | Código de respuesta |
| `duration_ms` | número ≥ 0 | Sí | Duración en milisegundos, con un decimal |

**Datos personales o sensibles:** La URL real puede llevar identificadores o texto buscado: se envía la plantilla, sin query.

**Entrega:** batch.

#### 19. `page_load_recorded`

Una pantalla ha cargado desde cero. Los cambios de pantalla dentro de la aplicación no cuentan. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `route` | pantalla | Sí | Plantilla de la pantalla |
| `lcp_ms` | número ≥ 0 | Sí | Largest Contentful Paint: cuándo aparece el contenido principal |
| `ttfb_ms` | número ≥ 0 | No | Time to First Byte, si el navegador lo da. Separa servidor de navegador |
| `fcp_ms` | número ≥ 0 | No | First Contentful Paint, si el navegador lo da: cuándo deja de estar en blanco |

**Datos personales o sensibles:** No se envían ni el navegador ni la IP.

**Entrega:** batch.

#### 28. `web_vital_recorded`

El navegador ha dado la medida de estabilidad o de respuesta de una visita. Llega al ocultar la página, cuando ya se ha usado. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `route` | pantalla | Sí | Pantalla en la que ocurrió |
| `metric` | `cls`, `inp` | Sí | Cumulative Layout Shift: cuánto salta el contenido. Interaction to Next Paint: cuánto tarda en responder a un clic o una tecla |
| `value` | número ≥ 0 | Sí | `cls`, sin unidad; `inp`, en milisegundos |
| `metric_id` | texto | Sí | Identificador al azar de la medida. Une una medida con su corrección |

**Datos personales o sensibles:** No. El elemento que se movió o se pulsó no se envía.

**Entrega:** batch.

#### 20. `cache_lookup_recorded`

Se ha consultado una caché de la API. **Lo emite:** la API. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `cache_name` | `incident_summary`, `assets` | Sí | Qué caché |
| `result` | `hit`, `miss` | Sí | Si evitó ir al almacenamiento |

**Datos personales o sensibles:** No.

**Entrega:** batch.

### Errores

#### 21. `frontend_error_captured`

El backoffice ha fallado con un error no gestionado. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `source` | `render`, `window_error`, `unhandled_rejection` | Sí | `render`: `error.tsx` o `global-error.tsx`. Los otros dos, eventos del navegador |
| `route` | pantalla | Sí | Pantalla |
| `error_name` | texto | Sí | Clase del error, por ejemplo `TypeError` |
| `fingerprint` | texto | Sí | SHA-256 de `error_name` más el archivo, la línea y la columna de la primera traza. Agrupa repeticiones |
| `digest` | texto | No | Código de Next.js. Solo en errores del servidor |
| `release` | texto | No | Commit desplegado. Se omite si el despliegue no lo expone |

**Datos personales o sensibles:** Posible: el mensaje y la traza pueden incluir datos de la pantalla. No se envían; se agrupa por `fingerprint`.

**Entrega:** stream.

#### 22. `api_error_recorded`

La API ha respondido con un 500 o un 503. **Lo emite:** la API. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `method` | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Sí | Método |
| `route` | ruta de API | Sí | Plantilla de la ruta |
| `status_code` | `500`, `503` | Sí | 500: fallo nuestro. 503: almacenamiento no disponible |
| `exception_type` | texto | Sí | Clase de la excepción |
| `release` | texto | No | Commit desplegado. Se omite si el despliegue no lo expone |

**Datos personales o sensibles:** Posible: el mensaje de la excepción puede llevar datos. No se envía; está en el log, con el mismo `requestId`.

**Entrega:** stream.

#### 23. `api_request_failed`

El navegador no ha obtenido una respuesta utilizable. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `target` | `nexova_api`, `candidates_api` | Sí | A qué API iba |
| `method` | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Sí | Método |
| `route` | pantalla | Sí | Pantalla desde la que se llamó, no la URL llamada |
| `reason` | `no_connection`, `unreadable_response`, `missing_config` | Sí | Por qué no sirvió |

**Datos personales o sensibles:** La URL llamada puede llevar el identificador de un candidato: se envía la pantalla.

**Entrega:** stream.

### Navegación

#### 24. `page_viewed`

Se ha abierto una pantalla. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `route` | pantalla | Sí | Plantilla de la ruta |
| `section` | `dashboard`, `candidates`, `incidents`, `suppliers`, `inventory`, `account`, `auth`, `other` | Sí | Sección del menú a la que pertenece |
| `previous_route` | pantalla | No | Pantalla anterior. Se omite en la primera |

**Datos personales o sensibles:** La URL real lleva el identificador de la candidatura o un token: se envía la plantilla, sin query.

**Entrega:** batch.

#### 25. `form_started`

Primer cambio en un campo del formulario desde que se abrió. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `form_id` | `candidate_create`, `candidate_edit`, `incident_create`, `supplier_create`, `inbound_order_create`, `outbound_order_create`, `profile_edit` | Sí | Qué formulario |

**Datos personales o sensibles:** No. No se envía ningún valor.

**Entrega:** batch.

#### 26. `form_abandoned`

Se ha dejado un formulario empezado sin completarlo. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `form_id` | `candidate_create`, `candidate_edit`, `incident_create`, `supplier_create`, `inbound_order_create`, `outbound_order_create`, `profile_edit` | Sí | Qué formulario |
| `reason` | `navigation`, `tab_closed`, `session_expired` | Sí | Cómo se dejó |
| `duration_seconds` | entero ≥ 0 | Sí | Segundos desde `form_started` |
| `failed_attempts` | entero ≥ 0 | Sí | Envíos fallidos antes de dejarlo |

**Datos personales o sensibles:** No. No se envía ningún valor.

**Entrega:** batch.

#### 27. `list_filtered`

Se ha aplicado un filtro en un listado. **Lo emite:** el backoffice. **`userId`:** si hay sesión.

| Propiedad | Tipo | Obligatoria | Descripción |
| --- | --- | --- | --- |
| `list_id` | `candidates`, `incidents`, `suppliers` | Sí | Qué listado |
| `filter_name` | `search`, `status`, `stage`, `origin`, `branch`, `category`, `country` | Sí | Qué filtro |
| `filter_value` | texto | No | Opción elegida. Se omite siempre con `search` |

**Datos personales o sensibles:** Sí en el origen: el buscador recibe nombres de personas. Con `search` solo se envía que se usó.

**Entrega:** batch.

---

## 7. Estrategia de entrega

**El criterio es una pregunta: si este dato llega mañana en vez de ahora, ¿alguien pierde la ocasión de actuar?** Si la respuesta es sí, va en stream; si no, en batch. El volumen no decide el modo: solo decide los [límites de frecuencia](#límites-de-frecuencia).

| Modo | Qué significa aquí | Eventos |
| --- | --- | --- |
| **Stream** | Se envía solo y al momento. Debe poder consultarse en menos de un minuto | 8 |
| **Batch** | Se acumula y se envía en grupo. El backoffice, cada 10 s o 20 eventos; la API, cada 5 minutos o 200 eventos | 20 |

El backoffice espera menos porque una pestaña se puede cerrar en cualquier momento; el proceso de la API no. Con 10 s de espera, sus eventos en stream (los dos de inventario, `login_failed`, `frontend_error_captured` y `api_request_failed`) salen en el mismo lote que los demás y siguen llegando en menos de un minuto.

### En stream

| Evento | Por qué no puede esperar | Quién actúa | Cuándo avisar |
| --- | --- | --- | --- |
| `stock_threshold_triggered` | Reponer tarda, y mientras tanto siguen saliendo unidades. Si el aviso llega tarde, el siguiente alumno se queda sin material | Elena; Patricia si es material de incorporación | Siempre |
| `kit_cost_variance_detected` | Reclamar un precio es más fácil antes de pagar la factura y de hacer el siguiente pedido | Elena y Laura | Siempre |
| `login_failed` | Una subida repentina es un posible ataque, o una caída que deja a la plantilla fuera | Sergio | 10 en 5 minutos con el mismo `reason` |
| `access_denied` | Si una cuenta está comprometida, cada minuto cuenta para bloquearla | Sergio | 5 de la misma cuenta en 10 minutos |
| `password_reset_requested` | Si el correo no sale, hay personas que no pueden entrar a trabajar en ese momento | Sergio | 2 `delivery_failed` en 15 minutos |
| `frontend_error_captured` | Tras un despliegue, decide si se revierte. Cada minuto de espera es una pantalla rota para todos | Sergio | El mismo `fingerprint` en 3 sesiones distintas |
| `api_error_recorded` | El servidor está fallando ahora: hay que revertir o actuar sobre la base de datos | Sergio | 3 en 5 minutos |
| `api_request_failed` | Una caída de red o de despliegue hay que atenderla mientras dura | Sergio | 3 sesiones distintas en 5 minutos |

Los umbrales de aviso son valores iniciales sin datos detrás. Se revisan con el primer mes de uso real.

### En batch

| Evento | Por qué puede esperar |
| --- | --- |
| `inbound_order_created` | La producción de material se planifica por semanas. Saber hoy o mañana que llegó un lote no cambia el plan |
| `outbound_order_created` | El ritmo de consumo solo se ve acumulando días. La reposición urgente ya la avisa `stock_threshold_triggered` |
| `direct_stock_edit_rejected` | El intento ya fue rechazado y no hay daño que frenar. La decisión, capacitar o ajustar permisos, depende de cuántas veces ocurre en cada oficina |
| `order_validation_failed` | Rediseñar un campo pide ver un patrón, no un caso |
| `order_rejected` | Quien registra la orden ya ve el motivo en pantalla. Subir el mínimo o traspasar material se decide con varios casos |
| `product_created` | Decide si construir una pantalla: es una decisión de planificación |
| `supplier_rate_updated` | El cambio lo hace alguien de la casa, que ya lo conoce. Lo valioso es el historial |
| `incident_file_analyzed` | El uso de la herramienta se valora por meses |
| `incident_file_rejected` | La persona ya ve el error. Cambiar el límite o las instrucciones pide ver qué motivo se repite |
| `incident_status_changed` | Los tiempos de resolución se comparan por periodos |
| `login_succeeded` | La adopción se mira por semanas |
| `session_expired` | Alargar la sesión se decide con la proporción de cortes, no con uno |
| `api_latency_recorded` | Elegir qué consulta optimizar pide percentiles de varios días |
| `page_load_recorded` | Igual que la latencia: sirve la distribución, no una carga suelta |
| `web_vital_recorded` | Igual que la carga: una visita lenta no decide nada |
| `cache_lookup_recorded` | Una proporción de aciertos solo tiene sentido acumulada |
| `page_viewed` | Reordenar el menú es una decisión de meses |
| `form_started` | Es el divisor de una tasa: solo sirve acumulado |
| `form_abandoned` | Rediseñar un formulario pide una tasa estable |
| `list_filtered` | Elegir un filtro por defecto pide ver el uso de semanas |

### Eventos que no se pueden perder

Batch quiere decir «sin prisa», no «sin importancia». Un lote guardado en memoria desaparece si la API se reinicia, y en siete eventos eso no es aceptable:

| Eventos | Por qué |
| --- | --- |
| Los cinco obligatorios | El BRIEFING los exige de punta a punta. Además, `stock_threshold_triggered` solo se emite al cruzar el mínimo: si se pierde, no hay un segundo aviso |
| `incident_status_changed` · `supplier_rate_updated` | La base de datos guarda solo el último valor. El evento es la única copia del historial |

**Los cinco obligatorios los emite el backoffice, no la API** (decisión de Diego, 24/12/2026): el encargo de la captura pide que todo pase por `track()`. La API calcula el cruce del mínimo y la desviación de costo, y los devuelve en la respuesta de la orden. Tiene dos consecuencias: una orden registrada sin pasar por el backoffice no deja evento, y si falla el envío tras los reintentos, el evento se pierde. La orden sigue en la base de datos, así que el recuento se puede reconstruir. La cola en disco queda para cuando los emita la API.

Con la API como emisora, estos siete se escriben en una cola en disco antes de responder a la petición, dentro del volumen `api-storage` que ya sobrevive a los despliegues. Se borran de ella cuando el almacén confirma que los tiene. Si la escritura falla, la operación sigue y queda anotado en el log. En el resto, perder un lote por un reinicio es aceptable: son tendencias.

### Límites de frecuencia

*Debounce*: esperar a que la persona pare y contar una vez. *Throttle*: dejar pasar como mucho N por periodo.

| Evento | Límite |
| --- | --- |
| `direct_stock_edit_rejected` | 60 por minuto en total, contando todas las peticiones |
| `login_failed` | Ninguno propio: hay uno por intento de una persona. Vale el de la [ruta que recibe eventos](#reglas-del-envío) |
| `access_denied` | 20 por minuto y `userId` |
| `frontend_error_captured` | 1 por `fingerprint` y minuto en cada pestaña, y 20 por carga de página |
| `api_error_recorded` | 10 por minuto para la misma ruta y `exception_type` |
| `api_request_failed` | 1 cada 30 s para el mismo `target` y `reason`, en cada pestaña |
| `page_viewed` | La misma pantalla dos veces en menos de 1 s cuenta una. Un cambio de filtros en la URL no es otra visita |
| `form_started` | 1 vez por apertura del formulario |
| `form_abandoned` | 1 vez por apertura del formulario |
| `list_filtered` | Buscador: debounce de 1 s desde la última tecla. Desplegables: al elegir, y volver a «Todos» no emite |

- **El buscador necesita su propio debounce.** [`CandidateFilters.tsx`](../../uis/backoffice/components/CandidateFilters.tsx) ya espera 300 ms para actualizar la URL. Es poco para contar: quien duda a mitad de un nombre produciría dos búsquedas.
- **Con un límite activo, el recuento es un mínimo.** Un ataque de 5.000 intentos se verá como una meseta en el tope. Basta para avisar, y evita que el ataque llene también la base de telemetría. Vale también para `direct_stock_edit_rejected`: el límite se aplica antes de la cola en disco.
- **`api_latency_recorded` y `cache_lookup_recorded` no tienen límite**, aunque son los más numerosos: limitarlos por minuto borraría justo las horas punta, que son las que interesan. Con unas 120 personas en plantilla el volumen es asumible. Si se pasan los 50.000 al día, se guarda una muestra aleatoria y se añade una propiedad `sample_rate`, lo que sube el evento a `1.1.0`.

### Reglas del envío

1. **Al ocultar o cerrar la pestaña** se envía lo pendiente con `sendBeacon`. No admite cabeceras, pero no hacen falta: la ruta es pública, y la cuenta y la sesión van dentro de cada evento. Entre orígenes distintos exige `allow_credentials` en el CORS de la API.
2. **Si el envío falla**, se reintenta a los 2, 4 y 8 segundos con el mismo `eventId`. Después se descarta el lote: la telemetría no es crítica y no se guarda nada en disco. Un `4xx` no se reintenta, salvo `408` y `429`, porque repetirlo daría el mismo error.
3. **Un evento atrasado no se atribuye a otra persona.** `userId`, `sessionId` y `timestamp` se leen al capturar el evento, no al enviarlo. En `session_expired`, `userId` es siempre nulo.
4. **La ruta que recibe eventos** acepta hasta 50 por petición y 64 KB. Limita a 300 eventos por minuto: por cuenta si hay sesión y por dirección IP si no la hay. Por IP para todos no valdría, porque una oficina entera comparte la misma. La IP se usa en memoria para contar y no se guarda. En producción hay que leerla de `X-Forwarded-For`, que añade Caddy: sin eso, todos los envíos parecerían venir de una sola dirección.
5. **El almacén añade la hora de recepción** en una columna propia, fuera del sobre. El reloj de un portátil puede estar mal, y así se detecta.
6. **Apagada por defecto.** Se activa con una variable de entorno en producción, para que las pruebas en local no ensucien los datos.
7. **La telemetría no se mide a sí misma.** Las peticiones a la ruta de eventos no emiten `api_latency_recorded` ni `api_request_failed`: cada envío generaría otro.

---

## 8. Riesgos y exclusiones

### Ideas descartadas

No completan la frase de admisión, u otro evento ya responde.

| Idea | Por qué no entra |
| --- | --- |
| Cierre de sesión voluntario | Nadie cambiaría nada al saberlo. El que molesta es el involuntario, y ese es `session_expired` |
| Clics y movimiento del ratón | Mucho volumen y ninguna decisión asociada que no cubran ya `page_viewed` y `form_abandoned` |
| Consulta del stock de un producto | Mirar no es una demanda: la demanda real está en las salidas y en `order_rejected` |
| Stock repuesto por encima del mínimo | Se deduce de `inbound_order_created` |

### Datos que no se capturan por privacidad

| Dato | Qué se pierde | Por qué compensa |
| --- | --- | --- |
| Quién recibe el material (`assigned_to`) | Contar entregas por persona desde la telemetría | Es un nombre real. La orden lo guarda, y se llega con `order_id` y permiso para verla |
| Email en claro de un login fallido | Saber de un vistazo a qué cuenta atacan | A veces la gente escribe la contraseña en ese campo. `login_failed` solo cuenta intentos y motivos |
| Texto escrito en los buscadores | Saber qué se busca y no se encuentra | Son nombres de personas. `list_filtered` guarda que se buscó, sin el texto |
| IP y navegador | Distinguir un ataque desde un solo origen de uno repartido, y los fallos de un navegador concreto | Identifican a la persona y su equipo. Si hace falta para frenar un ataque, su sitio es el log de acceso del servidor web, no la telemetría |
| Mensaje y traza de los errores | Leer el error desde el panel | Pueden arrastrar datos de la pantalla. `requestId` lleva al log |
| Actividad sobre una candidatura concreta | Ver el recorrido de cada candidatura | Son personas ajenas a Nexova que no esperan este seguimiento |

### Datos que no se capturan por costo

| Dato | Por qué no compensa |
| --- | --- |
| Grabación de sesiones | Es lo más caro de almacenar y lo más invasivo. `form_abandoned` ya dice dónde mirar |
| Duración de cada consulta a la base de datos | Multiplica los eventos por petición. Primero `api_latency_recorded` señala la ruta lenta; después se mide esa en local |
| Latido de «sigo aquí» cada pocos segundos | Mucho volumen para saber el tiempo en pantalla, que no decide nada |
| Web pública | Pide consentimiento de cookies y tiene otras preguntas. Sería otro plan |

### Riesgos que quedan

| Riesgo | Qué hacemos |
| --- | --- |
| **Se usa para vigilar a la plantilla.** `userId` y `page_viewed` juntos dibujan la jornada de una persona | Los paneles muestran grupos, nunca personas. El detalle por `userId` queda para investigar un incidente, con acceso restringido. Hay que informar a la plantilla antes de activarla |
| **Un cero se lee como «todo bien»** | `direct_stock_edit_rejected` solo ve llamadas a la API. Un cambio hecho directamente en Supabase es invisible, y el panel debe decirlo |
| **Una media de costo con pocos datos.** Con una sola entrada previa, un 10 % puede ser ruido | `baseline_orders` viaja en el evento, para dar menos peso a esos avisos |
| **`login_failed` no ve un ataque directo a la API.** Quien ataca no usa el formulario | Para eso tiene que emitirlo también la API, con la cuenta sustituida por un HMAC. Queda pendiente, junto con limitar los intentos |
| **Demasiados avisos acaban ignorados** | Solo 8 de 28 eventos avisan, y se revisan al mes |
| **Eventos falsos.** La ruta acepta envíos sin sesión | Límite de frecuencia y esquema cerrado. La ruta **solo admite los eventos que emite el backoffice**: nadie puede inventarse una orden desde fuera |
| **Un evento de negocio sin sus datos previos (R1 a R4)** | No se instrumenta a medias: primero el modelo de inventario |
| **Costos y tarifas son confidenciales** | Mismo acceso restringido que el inventario. No se copian a paneles abiertos |

### Conservación

El BRIEFING no fija plazos. Estos están aprobados (24/12/2026):

| Eventos | Plazo | Por qué |
| --- | --- | --- |
| Autenticación, rendimiento, errores y navegación | 90 días | Sus decisiones miran semanas. Después solo quedan recuentos diarios sin `userId` |
| Negocio e inventario | 24 meses, con `userId` borrado a los 90 días | Permite comparar una campaña de matrículas con la del año anterior. Para eso no hace falta saber quién registró la orden |
