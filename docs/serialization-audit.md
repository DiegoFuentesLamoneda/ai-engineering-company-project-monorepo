# Auditoría de serialización de la API

Qué devolvía cada endpoint de [`services/api/`](../services/api/), quién lo consume, qué debería devolver y qué se ha cambiado. Rama `feature/serialization-audit`, salida de `main`.

**Fecha:** 23/12/2026 · **Alcance:** los 31 endpoints que publica `/openapi.json`. Su único consumidor en este repositorio es el backoffice ([`uis/backoffice/`](../uis/backoffice/)).

| Fase | Estado |
| --- | --- |
| 1 — Auditoría | ✅ |
| 2 — Implementación | ✅ |
| 3 — Verificación | ✅ |

## Resultado

| Estado original | Significado | Endpoints |
| --- | --- | --- |
| ✅ Ya serializado | Modelo de respuesta explícito y ajustado a lo que hace falta | 10 |
| ⚠️ Parcialmente serializado | Tiene modelo, pero sobran campos o es el mismo que se guarda; o la respuesta no se declara | 21 |
| ❌ Sin serializar | Devuelve el objeto del ORM o un diccionario sin tipar | 0 |

- **No hay fugas de secretos.** Ninguna respuesta incluye `hashed_password`, hashes de enlaces de restablecimiento ni objetos del ORM.
- **Lo más grave es el registro (nº 7):** es público y devuelve el email.
- **El defecto más repetido:** proveedores, incidencias y perfiles usan una sola clase para guardar y para responder. Hoy no filtra ningún secreto, pero un campo interno añadido mañana saldría por la API sin que nadie lo decidiera.

### Cómo se ha hecho

Para cada endpoint se han leído tres cosas: su decorador y lo que devuelve el handler, el schema de respuesta, y los componentes del backoffice que usan esa respuesta. «Campos que lee la interfaz» sale de ese código, no de lo que declaran sus tipos.

**Estado actual** en las tablas: los 31 endpoints están en ✅. Si al lado hay un schema, es lo que ha cambiado; si no, no necesitaba cambios. La comprobación, en [Verificación](#verificación).

## Autenticación — [`auth`](../services/api/app/domains/auth/router.py) y [`password_resets`](../services/api/app/domains/password_resets/router.py)

| Nº | Endpoint | Propósito | Respuesta original | Campos que lee la interfaz | Estado original | Estado actual |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `POST /auth/login` | Iniciar sesión | `Token`: `access_token`, `token_type`, `expires_in` | `access_token` | ✅ | ✅ |
| 2 | `GET /auth/me` | Cuenta de quien llama | `Me`: `id`, `email`, `role` y el `Profile` entero | `email`, `profile.name`, `profile.phone`, `profile.address` | ⚠️ El perfil anidado añade su `id` y `user_id`, que repite el `id` de la cuenta | ✅ `Me` con `ProfileRead` |
| 3 | `POST /auth/forgot-password` | Pedir el enlace | `Message`: `message` | Nada: enseña un texto fijo | ✅ | ✅ |
| 4 | `POST /auth/reset-password` | Contraseña nueva con el enlace | `Message`: `message` | Nada | ✅ | ✅ |
| 5 | `POST /auth/change-password` | Cambiarla con sesión iniciada | `Token` | `access_token` | ✅ | ✅ |

`token_type` y `expires_in` no los lee la interfaz, pero son parte de la respuesta estándar de OAuth2, y el botón «Authorize» de `/docs` depende de ese formato.

## Cuentas y perfiles — [`users`](../services/api/app/domains/users/router.py) y [`profiles`](../services/api/app/domains/profiles/router.py)

| Nº | Endpoint | Propósito | Respuesta original | Campos que lee la interfaz | Estado original | Estado actual |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | `GET /users` | Listar cuentas (admin) | `list[UserPublic]`: `id`, `email`, `role`, `is_active`, `created_at` | Sin pantalla | ⚠️ El listado reutiliza el modelo de detalle | ✅ `UserListItem` |
| 7 | `POST /users` | Registrarse (**pública**) | `UserCreated`: `UserPublic` más el `Profile` entero | Nada: `register()` inicia sesión con los datos del formulario | ⚠️ **Devuelve el email**, además del perfil y su `user_id` | ✅ `UserCreated`: solo `id` |
| 8 | `GET /users/{user_id}` | Consultar una cuenta (la propia, o admin) | `UserPublic` | Sin pantalla | ✅ | ✅ |
| 9 | `PUT /users/{user_id}` | Editar email, contraseña o rol | `UserPublic` | Sin pantalla | ✅ | ✅ |
| 10 | `DELETE /users/{user_id}` | Borrar cuenta y perfil | `204` sin cuerpo | — | ⚠️ `response_model` sin declarar | ✅ `response_model=None` |
| 11 | `GET /profiles/me` | Mi perfil | `Profile`: `id`, `user_id`, `name`, `phone`, `address` | Sin llamada: usa `GET /auth/me` | ⚠️ Es el modelo que se guarda; expone la clave `user_id` | ✅ `ProfileRead` |
| 12 | `PUT /profiles/me` | Editar mi perfil | `Profile` | `name`, `phone`, `address` | ⚠️ Igual que el 11 | ✅ `ProfileRead` |

El email de los nº 8 y 9 se queda: piden token y solo responden al dueño de la cuenta o a un admin.

## Incidencias — [`incidents`](../services/api/app/domains/incidents/router.py)

| Nº | Endpoint | Propósito | Respuesta original | Campos que lee la interfaz | Estado original | Estado actual |
| --- | --- | --- | --- | --- | --- | --- |
| 13 | `POST /api/incidents/analyze` | Analizar el CSV de tickets | `AnalysisResponse` | Totales, reglas, categorías, estados, satisfacción y muestras | ⚠️ El handler está anotado como `dict[str, Any]`: el modelo solo lo pone el decorador | ✅ El handler devuelve `AnalysisResponse` |
| 14 | `GET /api/incidents/results/export` | Descargar el último análisis | Fichero `text/csv` | El fichero | ⚠️ `response_model` sin declarar | ✅ `response_model=None` |
| 15 | `POST /api/incidents` | Registrar una incidencia | `Incident` | `title` | ⚠️ Es el modelo que se guarda | ✅ `IncidentRead` |
| 16 | `GET /api/incidents` | Listar con filtros | `list[Incident]` | `id`, `title`, `description`, `category`, `status`, `origin`, `branch`, `created_at` | ⚠️ Modelo que se guarda; sobra `updated_at` | ✅ `IncidentListItem` |
| 17 | `GET /api/incidents/summary` | Totales del panel | `IncidentSummary` | Todos | ✅ | ✅ |
| 18 | `GET /api/incidents/{incident_id}` | Consultar una | `Incident` | Sin llamada | ⚠️ Igual que el 15 | ✅ `IncidentRead` |
| 19 | `PATCH /api/incidents/{incident_id}/status` | Cambiar el estado | `Incident` | Sustituye la fila del listado | ⚠️ Igual que el 15 | ✅ `IncidentRead` |

## Proveedores — [`suppliers`](../services/api/app/domains/suppliers/router.py)

| Nº | Endpoint | Propósito | Respuesta original | Campos que lee la interfaz | Estado original | Estado actual |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | `POST /suppliers` | Dar de alta | `Supplier` | Nada: vuelve al listado | ⚠️ Es el modelo que se guarda | ✅ `SupplierRead` |
| 21 | `GET /suppliers` | Listar con filtros | `list[Supplier]` | Todos salvo `notes` | ⚠️ Modelo que se guarda; sobra `notes`, que son observaciones internas | ✅ `SupplierListItem` |
| 22 | `GET /suppliers/{supplier_id}` | Consultar uno | `Supplier` | Sin llamada | ⚠️ Igual que el 20 | ✅ `SupplierRead` |
| 23 | `DELETE /suppliers/{supplier_id}` | Borrar y devolver el borrado | `Supplier` | Sin llamada | ⚠️ Igual que el 20 | ✅ `SupplierRead` |
| 24 | `PATCH /suppliers/{supplier_id}/rate` | Cambiar la tarifa | `Supplier` | Sustituye la fila del listado | ⚠️ Igual que el 20 | ✅ `SupplierRead` |
| 25 | `PATCH /suppliers/{supplier_id}/status` | Activar o suspender | `Supplier` | Sustituye la fila del listado | ⚠️ Igual que el 20 | ✅ `SupplierRead` |

## Inventario — [`inventory`](../services/api/app/domains/inventory/router.py)

| Nº | Endpoint | Propósito | Respuesta original | Campos que lee la interfaz | Estado original | Estado actual |
| --- | --- | --- | --- | --- | --- | --- |
| 26 | `GET /inventory/products` | Listar activos con stock | `list[AssetRead]` | Todos | ✅ | ✅ |
| 27 | `POST /inventory/products` | Dar de alta un activo | `AssetRead` | Sin pantalla | ✅ | ✅ |
| 28 | `GET /inventory/products/{id}` | Consultar un activo | `AssetRead` | `current_stock`, `name`, `office` | ✅ | ✅ |
| 29 | `POST /inventory/orders/inbound` | Registrar una entrada | `AssetEntryRead` con `asset` anidado | `quantity`, `asset.name`, `asset.sku` | ⚠️ `asset_id` y `asset.id` son el mismo dato; `asset.office` repite `office` | ✅ `AssetEntryRead` plano |
| 30 | `POST /inventory/orders/outbound` | Registrar una salida | `AssetExitRead` con `asset` anidado | `quantity`, `exit_type`, `assigned_to`, `asset_id`, `asset.name`, `asset.sku` | ⚠️ Igual que el 29 | ✅ `AssetExitRead` plano |
| 31 | `GET /inventory/orders` | Listar entradas y salidas | `InventoryOrders` con `asset` anidado en cada fila | Los de la orden, `user_uuid`, `asset.name`, `asset.sku` | ⚠️ Igual que el 29, en cada fila; `asset.category` no se lee | ✅ Filas planas |

## Payload de salida objetivo

Los campos que se van se marcan ~~así~~.

| Nº | Schema de salida | Campos | Por qué |
| --- | --- | --- | --- |
| 2 | `Me` con `ProfileRead` | `id`, `email`, `role`, `profile { name, phone, address }` · ~~`profile.id`~~ ~~`profile.user_id`~~ | El perfil es de quien llama: sus claves no aportan nada. `email` se permite aquí porque es el propio. `id` y `role` identifican la sesión: con ellos se llama a `/users/{user_id}` y se sabe qué permisos hay |
| 6 | `list[UserListItem]` | `id`, `email`, `role`, `is_active` · ~~`created_at`~~ | Lo que un admin necesita para localizar una cuenta. La fecha está en el detalle |
| 7 | `UserCreated` | `id` · ~~`email`~~ ~~`role`~~ ~~`is_active`~~ ~~`created_at`~~ ~~`profile`~~ | Ruta sin sesión: no repite datos personales. El `id` es el recurso creado, el mismo de la cabecera `Location` |
| 10 | `response_model=None` | Sin cuerpo | `204` por definición. Se declara para que se vea que es una decisión |
| 11, 12 | `ProfileRead` | `name`, `phone`, `address` · ~~`id`~~ ~~`user_id`~~ | Igual que el 2. `Profile` queda solo para guardar |
| 13 | `AnalysisResponse` | Sin cambios de campos | El handler pasa a construir y devolver el modelo, no un `dict`. La interfaz no lee `satisfaction.closed_records`, pero se queda: es la cifra de tickets cerrados que da el briefing de Roberto Díaz |
| 14 | `response_model=None` | Fichero CSV | Pydantic no valida un fichero. Se declara, y `/docs` sigue anunciando `text/csv` |
| 15, 18, 19 | `IncidentRead` | `id`, `title`, `description`, `category`, `status`, `origin`, `branch`, `created_at`, `updated_at` | Mismos campos, en una clase distinta de la que se guarda. `updated_at` se queda: es lo que cambia el `PATCH` |
| 16 | `list[IncidentListItem]` | Los de `IncidentRead` · ~~`updated_at`~~ | La fila no lo enseña. `description` se queda: se ven sus dos primeras líneas |
| 20, 22–25 | `SupplierRead` | `id`, `name`, `country`, `categories`, `monthly_rate`, `currency`, `contract_renewal_date`, `status`, `contact_email`, `notes`, `updated_at` | Mismos campos, en una clase distinta de la que se guarda. El detalle sí lleva `notes` |
| 21 | `list[SupplierListItem]` | Los de `SupplierRead` · ~~`notes`~~ | Las observaciones internas no se enseñan en el directorio. `updated_at` se queda: es el «Desde el…» de la tarifa |
| 29 | `AssetEntryRead` | `id`, `asset_id`, `asset_name`, `asset_sku`, `quantity`, `supplier`, `office`, `created_at`, `user_uuid` · ~~`asset`~~ | Proyección plana: ver la tabla siguiente |
| 30 | `AssetExitRead` | `id`, `asset_id`, `asset_name`, `asset_sku`, `quantity`, `exit_type`, `assigned_to`, `office`, `created_at`, `user_uuid` · ~~`asset`~~ | Igual que el 29 |
| 31 | `InventoryOrders` | `entries: list[AssetEntryRead]`, `exits: list[AssetExitRead]` | La fila necesita los mismos campos que la respuesta del alta: no hace falta otro schema |

## Relaciones: anidar, solo ID o proyección plana

| Relación | Antes | Decisión | Motivo |
| --- | --- | --- | --- |
| Cuenta → perfil, en `GET /auth/me` | Objeto completo | **Anidado, sin claves** | La pantalla de perfil necesita todo su contenido, y así basta una petición |
| Cuenta → perfil, en `POST /users` | Objeto completo | **No se incluye** | Nadie lo lee y son datos personales en una ruta pública |
| Orden → activo | `asset_id` y objeto `asset` | **Proyección plana**: `asset_id`, `asset_name`, `asset_sku` | La interfaz solo enseña nombre y SKU. El ticket NXV-0201 fija `asset_id` como nombre literal, y el enunciado pide no exponer una clave foránea si ya hay un objeto anidado. Sin objeto anidado se cumplen los dos |
| Orden → quien la registró | `user_uuid` | **Solo ID** | Nombre literal del ticket, y la columna «Registrada por» lo enseña. Las cuentas están en otra base de datos (TinyDB): resolver el nombre sería una consulta más y sacaría datos personales |

Incidencias y proveedores no tienen relaciones: sus campos son valores, no referencias.

## Entrada: qué puede escribir el cliente

Ya estaba bien y no cambia. Todos los cuerpos JSON usan un schema propio con `extra="forbid"`, así que un campo que no toca es un `422` (`400` en el gestor de incidencias), no algo que se ignora en silencio.

| Endpoint | Schema de entrada | Lo que pone el sistema |
| --- | --- | --- |
| `POST /users` | `UserCreate` | `id`, `role`, `is_active`, `created_at`, hash |
| `PUT /users/{user_id}` | `UserUpdate` | El resto; `role` solo lo cambia un admin |
| `PUT /profiles/me` | `ProfileUpdate` | `id`, `user_id` |
| `POST /auth/forgot-password`, `/reset-password`, `/change-password` | `ForgotPasswordRequest`, `ResetPasswordRequest`, `ChangePasswordRequest` | — |
| `POST /api/incidents` | `IncidentCreate` | `id`, `status`, fechas |
| `PATCH /api/incidents/{incident_id}/status` | `StatusUpdate` | `updated_at` |
| `POST /suppliers` | `SupplierCreate` | `id`, `updated_at` |
| `PATCH /suppliers/{supplier_id}/rate`, `/status` | `RateUpdate`, `StatusUpdate` | `updated_at` |
| `POST /inventory/products` | `AssetCreate` | `id`; el stock se calcula |
| `POST /inventory/orders/inbound`, `/outbound` | `AssetEntryCreate`, `AssetExitCreate` | `id`, `created_at`, `user_uuid` (del token) |

`POST /auth/login` recibe el formulario estándar de OAuth2, y `POST /api/incidents/analyze`, un fichero.

## Cambios aplicados

| Dominio | Qué cambia | Nº |
| --- | --- | --- |
| [`profiles`](../services/api/app/domains/profiles/schemas.py) | `ProfileRead` para responder; `Profile` queda solo para guardar | 11, 12 |
| [`auth`](../services/api/app/domains/auth/schemas.py) | `Me` anida `ProfileRead` | 2 |
| [`users`](../services/api/app/domains/users/schemas.py) | `UserListItem` para el listado; `UserCreated` se queda en el `id` | 6, 7, 10 |
| [`incidents`](../services/api/app/domains/incidents/schemas.py) | `IncidentListItem` e `IncidentRead`; el análisis devuelve su modelo, no un `dict` | 13–16, 18, 19 |
| [`suppliers`](../services/api/app/domains/suppliers/schemas.py) | `SupplierListItem` y `SupplierRead` | 20–25 |
| [`inventory`](../services/api/app/domains/inventory/schemas.py) | Órdenes planas. La consulta del listado lee solo el nombre y el SKU del activo, no la fila entera | 29–31 |

- **El backoffice cambia a la vez.** Sus tipos ([`uis/backoffice/types/`](../uis/backoffice/types/)) describen las respuestas nuevas, así que el compilador avisa si una pantalla lee un campo que ya no llega.
- **Una prueba vigila el contrato.** [`test_serialization.py`](../services/api/tests/test_serialization.py) falla si una ruta no declara `response_model`, si responde con un modelo de los que se guardan, si aparece un campo secreto o una clave interna, o si una ruta pública devuelve un email. Contra el código anterior a estos cambios, falla.

## Verificación

Hecha el 23/12/2026 con la API real en marcha y bases de datos temporales, con las semillas del proyecto: no se ha tocado Supabase.

| Comprobación | Resultado |
| --- | --- |
| Pruebas de la API (`uv run python -m unittest discover -s tests`) | 425 en verde, incluido el contrato de [`test_serialization.py`](../services/api/tests/test_serialization.py) |
| Los 31 endpoints por HTTP, comparando el conjunto exacto de campos | 31 de 31 |
| Cuatro endpoints desde `/docs` | Forma esperada: capturas debajo |
| Backoffice compilado contra esa API: registro, perfil, proveedores, inventario e incidencias | Sin errores de consola ni de red |
| Acciones de escritura desde la pantalla: registrar una entrada, suspender un proveedor, cambiar el estado de una incidencia | `201`, `200` y `200`; la pantalla se actualiza |
| `npm run typecheck`, `lint` y `build` del backoffice | En verde |

### Desde `/docs`

| Endpoint | Qué se ve | Captura |
| --- | --- | --- |
| `POST /users` | `201` solo con el `id`: ni email ni perfil | ![POST /users](./screenshots/serialization-docs-register.png) |
| `GET /auth/me` | `200` con el email propio; el perfil ya no trae `id` ni `user_id` | ![GET /auth/me](./screenshots/serialization-docs-me.png) |
| `GET /suppliers` | `200` sin `notes` en las filas | ![GET /suppliers](./screenshots/serialization-docs-suppliers.png) |
| `GET /inventory/orders` | `200` con `asset_name` y `asset_sku` en plano, sin objeto `asset` | ![GET /inventory/orders](./screenshots/serialization-docs-orders.png) |

### Tamaño de la respuesta

Los mismos datos contra el código anterior y el actual, en bytes:

| Endpoint | Antes | Ahora | Diferencia |
| --- | --- | --- | --- |
| `POST /users` | 311 | 45 | −86 % |
| `GET /auth/me` | 251 | 158 | −37 % |
| `GET /suppliers` | 4723 | 3840 | −19 % |
| `GET /inventory/orders` | 2400 | 2013 | −16 % |

## Fuera de alcance

- **`POST /users` responde `409` si el email ya existe**, así que permite averiguar si alguien tiene cuenta. Es un comportamiento del registro, no de la serialización, y cambiarlo exige confirmar el email por correo.
- **Paginar los listados.** Reduce la respuesta, pero cambia el contrato y las pantallas.
