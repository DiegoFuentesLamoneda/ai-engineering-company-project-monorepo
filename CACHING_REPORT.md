# Informe de caché

Qué se guarda en caché en Nexova, qué no y por qué. Primero se mide y luego se decide.

> **En curso.** Está hecha la medición y la selección de candidatos. Faltan la implementación en la API, el frontend y las medidas de después.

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
