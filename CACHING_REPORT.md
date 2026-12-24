# Informe de caché

Qué se guarda en caché en Nexova, qué no y por qué. Primero se mide y luego se decide.

## 1. Cómo se ha medido

- **Con qué:** el middleware [`timing.py`](./services/api/app/timing.py) escribe en el log una línea por petición: `GET /suppliers → 200 | 6.1ms`.
- **Contra qué:** una API aparte en local, con datos inventados. No se han tocado los datos reales.
- **Cuántas veces:** 20 peticiones por lectura y 5 por escritura, una detrás de otra. Se da la **mediana**, y el **p95** (casi ninguna tarda más).
- **¿Es estable?** Se midió dos veces. En la segunda, las lecturas candidatas dieron 41,4 ms (resumen) y 21,6 ms (activos): el orden no cambia.
- **Cómo repetirlo:** [`seed_performance.py`](./scripts/seed_performance.py) y [`measure_api.py`](./scripts/measure_api.py); los pasos están en [`scripts/README.es.md`](./scripts/README.es.md).

### Volumen de datos

| Datos | Antes (como hoy) | Después |
| --- | ---: | ---: |
| Incidencias | 100 | 5.000 |
| Proveedores | 15 | 500 |
| Cuentas | 3 | 120 |
| Activos | 6 | 2.000 |
| Entradas de inventario | 5 | 8.000 |
| Salidas de inventario | 3 | 12.000 |

120 cuentas son la plantilla de Nexova. El resto es un volumen elegido para la prueba: varios años de historial, no una previsión.

### Qué cambia con el volumen

| Lectura | Mediana antes | Mediana después | p95 después | Tamaño después |
| --- | ---: | ---: | ---: | ---: |
| `GET /inventory/orders` | 4,1 ms | **258,1 ms** | 277,2 ms | 5.001 KB |
| `GET /inventory/orders?office=Valencia` | 4,7 ms | **116,9 ms** | 147,1 ms | 2.496 KB |
| `GET /api/incidents` | 2,2 ms | **65,1 ms** | 76,3 ms | 1.479 KB |
| `GET /api/incidents/summary` | 1,9 ms | **39,0 ms** | 60,0 ms | **0,4 KB** |
| `GET /inventory/products` | 3,8 ms | **23,5 ms** | 42,0 ms | 257 KB |
| `GET /api/incidents/{id}` | 1,8 ms | 19,4 ms | 19,9 ms | 0,3 KB |
| `GET /inventory/products?office=Valencia` | 3,7 ms | 14,5 ms | 37,6 ms | 128 KB |
| `GET /suppliers` | 1,6 ms | 6,1 ms | 16,7 ms | 143 KB |
| `GET /inventory/products/{id}` | 3,9 ms | 3,9 ms | 17,6 ms | 0,1 KB |
| `GET /suppliers?country=Spain` | 1,5 ms | 3,1 ms | 4,8 ms | 80 KB |
| `GET /api/incidents?status=open` | 1,4 ms | 2,9 ms | 18,2 ms | 63 KB |
| `GET /suppliers/{id}` | 1,6 ms | 2,6 ms | 3,3 ms | 0,4 KB |
| `GET /profiles/me` | 1,3 ms | 2,2 ms | 6,6 ms | 0,1 KB |
| `GET /users` | 1,2 ms | 1,9 ms | 2,6 ms | 13 KB |
| `GET /auth/me` · `GET /users/{id}` | 1,4 · 1,2 ms | 1,7 ms | 2,1 · 2,9 ms | 0,2 KB |

### Lo que el Postgres local no enseña

En local la base de datos está en la misma máquina. La de verdad es Supabase, al otro lado de internet. La misma lectura del inventario, contra Supabase y **solo con 6 activos**:

| Lectura | Mediana | Conexión nueva |
| --- | ---: | ---: |
| Lista de activos con su stock | **140 ms** | 636 ms |
| Historial de órdenes | **175 ms** | — |

Casi todo es viaje de red: el inventario ya es lo más lento hoy, sin esperar a que crezcan los datos. Está medido dentro de la API, sin la parte HTTP, con 20 lecturas.

## 2. Todos los endpoints

Se cachea lo que cumple las tres cosas: **cuesta**, **se pide mucho** y **cambia poco**. La frecuencia es una **estimación** a partir de qué pantallas del backoffice llaman a cada ruta: todavía no hay datos de uso real. «—» en coste: no medido.

| Endpoint | Coste | Frecuencia | Cambia | ¿Candidato? |
| --- | --- | --- | --- | --- |
| `GET /api/incidents/summary` | Alto: 39 ms para 0,4 KB | Alta: al abrir el gestor y tras cada cambio de estado | Solo al crear una incidencia o cambiar su estado | ✅ **Sí** |
| `GET /inventory/products` | Alto: 24 ms en local, 140 ms con Supabase | Alta: tres pantallas, y otra vez tras cada orden | Solo al crear un activo o registrar una orden | ✅ **Sí** |
| `GET /inventory/orders` | El más alto: 258 ms | Baja: consulta puntual del historial | Con cada orden | ❌ Lleva nombres de empleados y le falta paginar |
| `GET /api/incidents` | Alto: 65 ms | Alta | Con cada incidencia | ❌ 1,5 MB por respuesta y 4 filtros: pide paginar |
| `GET /api/incidents/{id}` | Medio: 19 ms | Media | Con cada cambio de estado | ❌ Una clave por incidencia: casi nunca se repite |
| `GET /suppliers` | Bajo: 6 ms | Media | Poco | ❌ Se pide y cambia poco, pero no cuesta |
| `GET /suppliers/{id}` | Bajo: 3 ms | Baja | Poco | ❌ No cuesta |
| `GET /inventory/products/{id}` | 4 ms en local, más la red | Media: formulario de salida | Con cada orden | ❌ Es el stock que se mira antes de sacar material |
| `GET /auth/me` | Bajo: 2 ms | Muy alta | Poco | ❌ Dato de sesión |
| `GET /profiles/me` | Bajo: 2 ms | Baja | Poco | ❌ Dato personal |
| `GET /users` · `GET /users/{id}` | Bajo: 2 ms | Baja: solo administración | Poco | ❌ Datos personales |
| `GET /api/incidents/results/export` | — | Baja | Con cada análisis | ❌ Resultado de un usuario; ya sale con `no-store` |
| `POST /auth/login` | 162 ms | Media | — | ❌ Lento a propósito (bcrypt): frena a quien prueba contraseñas |
| `POST /api/incidents/analyze` | 4-11 ms con un fichero pequeño | Baja | Cada fichero es distinto | ❌ No se repite |
| `POST /auth/forgot-password` · `/auth/reset-password` · `/auth/change-password` | — | Muy baja | — | ❌ Escritura |
| `POST /users` · `PUT` y `DELETE /users/{id}` · `PUT /profiles/me` | — | Muy baja | — | ❌ Escritura |
| `POST /api/incidents` | 38 ms | Media | — | ❌ Escritura: **invalida** el resumen |
| `PATCH /api/incidents/{id}/status` | — | Media | — | ❌ Escritura: **invalida** el resumen |
| `POST /inventory/products` | — | Baja | — | ❌ Escritura: **invalida** los activos |
| `POST /inventory/orders/inbound` · `/outbound` | 12 · 11 ms | Media | — | ❌ Escritura: **invalidan** los activos |
| `POST /suppliers` · `PATCH …/rate` · `PATCH …/status` · `DELETE /suppliers/{id}` | 11 ms (`rate`) | Muy baja | — | ❌ Escritura |

**Lo más lento no es lo que se cachea.** `GET /inventory/orders` tarda más que nadie, pero su problema es que devuelve 20.000 filas de una vez. Una caché lo taparía y dejaría nombres de empleados copiados en memoria. Su arreglo es la paginación.

## 3. Decisiones en el backend

La caché es [`app/cache.py`](./services/api/app/cache.py): un diccionario en memoria con caducidad e invalidación, sin dependencias nuevas.

| | `GET /api/incidents/summary` | `GET /inventory/products` |
| --- | --- | --- |
| **Coste** | Lee las 5.000 incidencias para devolver 0,4 KB | Suma todas las entradas y salidas, y viaja a Supabase |
| **Frecuencia estimada** | Alta: cada vez que alguien abre el gestor | Alta: la piden tres pantallas |
| **Clave** | Una sola | La oficina: todas, Valencia o Miami |
| **TTL** | 60 s | 30 s |
| **La invalidan** | Crear una incidencia y cambiar su estado | Crear un activo, registrar una entrada y registrar una salida |
| **¿Datos privados?** | No: solo totales | No: nombre, SKU, categoría, oficina y stock |

### Resultado

Mismos datos de volumen y misma máquina que en el punto 1:

| Lectura | Antes | Después | p95 después | La primera, sin caché |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/incidents/summary` | 39,0 ms | **1,8 ms** | 2,8 ms | 38,0 ms |
| `GET /inventory/products` | 23,5 ms | **3,3 ms** | 3,8 ms | 25,6 ms |
| `GET /inventory/products?office=Valencia` | 14,5 ms | **2,6 ms** | 3,7 ms | 15,6 ms |
| Lista de activos contra Supabase, sin la parte HTTP | 140 ms | **menos de 0,1 ms** | – | 141 ms |

Lo que queda son 2-3 ms de comprobar el token y escribir la respuesta. El resto de endpoints sigue igual.

**A quién ayuda y a quién no.** Son 20 lecturas seguidas sin escrituras en medio: el mejor caso. Quien registra una orden o cambia un estado vuelve a esperar lo de antes, porque su escritura acaba de vaciar la caché. Gana quien solo consulta y quien pasa de una pantalla a otra. Cuántas lecturas aciertan de verdad se sabrá con uso real.

### Cómo se invalida

- **Al terminar cada escritura, aunque falle.** El guardado puede ir bien y cortarse la conexión después. Invalidar de más solo cuesta una lectura.
- **Se vacían todas las oficinas a la vez.** Una orden en Valencia también cambia la lista completa.
- **Una lectura que coincide con una escritura no se guarda.** Podría traer el dato de antes y dejarlo ahí 30 s.

### La caché no abre ninguna puerta

- El token se comprueba **antes** de mirar la caché: sin él, `401` aunque el dato esté guardado.
- Las dos rutas ya devolvían lo mismo a cualquier cuenta. No hay filtros por persona ni por rol que la clave pudiera saltarse.

Todo esto está probado en [`test_cache.py`](./services/api/tests/test_cache.py).

### Por qué no `lru_cache` ni Redis

- **`functools.lru_cache`** no caduca: un cambio hecho en el panel de Supabase no se vería hasta reiniciar la API.
- **Redis** se comparte entre procesos, pero la API corre en uno solo. Sería otro servicio que mantener y otro viaje de red. Hará falta el día que haya varios workers: entonces una escritura solo vaciaría la caché del suyo.

## 4. Decisiones en el frontend

**Con qué se ha medido:** [`measure_frontend.mjs`](./scripts/measure_frontend.mjs), con el backoffice compilado y los mismos datos de volumen. Los KB son los comprimidos, como en la pestaña Network. Los milisegundos son los que da el Profiler de React DevTools: la mediana de 5 pasadas.

### Lazy loading: dos componentes que solo aparecen tras una acción

| Componente | Cuándo se descarga | JS al abrir la pantalla | Al usarlo |
| --- | --- | ---: | ---: |
| [`IncidentResults`](./uis/backoffice/components/IncidentResults.tsx), el informe del CSV | Al subir un fichero | 194,9 → **190,3 KB** | 5,4 KB |
| [`SupplierRateForm`](./uis/backoffice/components/SupplierRateForm.tsx), el formulario de tarifa | Al ir a pulsar «Cambiar» | 190,4 → **190,0 KB** | 1,5 KB |

- **Por qué estos dos:** no se ven al abrir la pantalla. El informe no existe hasta que se sube un CSV, y quien solo consulta el directorio de proveedores no cambia ninguna tarifa.
- **La mejora es pequeña:** un 2 % en el informe y un 0,2 % en la tarifa, que no se nota. Casi todo el JavaScript es React y Next.js, y el backoffice no usa ninguna librería pesada (gráficos, editores) que diferir. No conviene repetirlo en más componentes de este tamaño.
- **Sin espera añadida:** el informe se pide a la vez que la API analiza el CSV, y el formulario, al poner el ratón o el foco en «Cambiar». Si aún no ha llegado, se ve un aviso de carga.

**Por qué `React.lazy` y no `next/dynamic`.** Se probaron los dos. `next/dynamic` añade código propio, y en componentes tan pequeños pesa casi lo mismo que se ahorra, o más:

| Pantalla | Antes | `next/dynamic` | `React.lazy` |
| --- | ---: | ---: | ---: |
| `/incidents/analyze` | 194,9 KB | 193,8 KB | **190,3 KB** |
| `/suppliers` | 190,4 KB | 192,4 KB (**peor**) | **190,0 KB** |

### `useMemo`: las filas del gestor de incidencias

Al cambiar un filtro, React volvía a construir la tabla entera con los datos **viejos**, justo antes de quitarla para enseñar «Cargando…». [`IncidentManagerList`](./uis/backoffice/components/IncidentManagerList.tsx) guarda ahora las filas con `useMemo`. Sus dependencias son la lista de incidencias y la función que cambia el estado: si no cambia ninguna, las filas son las mismas.

El `useMemo` no ayuda al cambiar el estado de una incidencia, porque ahí la lista sí es otra. Por eso cada fila ([`IncidentRow`](./uis/backoffice/components/IncidentRow.tsx)) lleva además `memo`, y solo se repinta la que cambia. Tiempo de React con 5.000 incidencias, midiendo cada pieza por separado:

| Acción | Antes | Solo `useMemo` | Solo `memo` | Los dos |
| --- | ---: | ---: | ---: | ---: |
| Filtrar por sede | 243,8 ms | 59,3 ms | 61,0 ms | **59,9 ms** |
| Cambiar un estado | 379,0 ms | 393,0 ms | 3,4 ms | **3,4 ms** |

- **Los 60 ms que quedan al filtrar** son pintar la lista nueva: trabajo necesario. Los quitaría la paginación.
- **`memo` solo casi bastaría.** El `useMemo` evita además comparar las 5.000 filas una a una, que son 1 o 2 ms. Se queda porque cuesta poco y no depende de que cada fila siga llevando su `memo`.
- **Con los datos de hoy no se nota:** con unas 100 incidencias, la tabla es 50 veces más pequeña.

### Lo que se midió o miró y se dejó como estaba

- **El desplegable de activos (2.000 opciones).** Parecía el candidato claro, pero escribir una letra en su formulario cuesta 0,6 ms. Un `useMemo` ahí no arregla nada.
- **El contador de incidencias críticas.** Un filtro trivial sobre una lista ya cargada.
- **Las notas de una candidatura.** Se ven siempre: diferirlas solo añadiría una espera.

## 5. Intercambio: frescura contra rendimiento

**El caso: el stock.** Con 30 s de caché, la lista puede enseñar 5 portátiles cuando queda 1.

- **¿Cuándo pasa?** Solo si el cambio no pasa por la API: alguien edita en el panel de Supabase o lanza un seed. Las órdenes del backoffice se ven al momento.
- **¿Qué se arriesga?** Que una persona lea un número viejo, **no que salga material que no hay**. Al registrar una salida, el stock se vuelve a calcular en la base de datos con la fila bloqueada. El formulario de salida también lo pide al momento.
- **¿Por qué 30 s?** Cubre pasar de la lista a un formulario y volver. Con 5 s casi nunca acertaría; con 10 minutos, un cambio hecho en Supabase parecería un error.
- **¿Por qué 60 s en el resumen?** Son totales para la dirección: nadie actúa sobre una incidencia concreta mirándolos.

**El del frontend: menos descarga a cambio de una petición más tarde.** Si la red falla justo al pulsar «Cambiar», el formulario no llega. Se ha probado: si falla la precarga, se vuelve a pedir al pulsar; si falla también esa, sale la pantalla de error con «Reintentar», y puede hacer falta recargar la página. También puede pasarle a quien tenga la página abierta durante un despliegue.

## 6. Qué no se cacheó y por qué

- **`GET /inventory/orders`, el más lento (258 ms).** Lleva a quién se asignó cada activo, y su problema es devolver 20.000 filas de una vez. Le toca paginación.
- **`GET /api/incidents` (65 ms).** Lo mismo: 1,5 MB por respuesta. Con cuatro filtros combinables, además, habría cientos de claves que casi nunca se repiten.
- **`GET /inventory/products/{id}`.** Es el stock que se mira justo antes de sacar material. Aquí la frescura vale más que los milisegundos.
- **`GET /suppliers`.** Se pide y cambia poco, pero tarda 6 ms. Más código a mantener para no notar nada.
- **`GET /auth/me`, perfiles y cuentas.** Datos de sesión y personales. Tardan 2 ms: no compensa el riesgo de enseñar los de otra persona.
