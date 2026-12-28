# Diseño del pipeline de desempeño de negocio

Diseño del pipeline que produce el **Reporte Semanal de Desempeño por Oficina y Programa** de Nexova, para Laura (CEO) y Elena (Gerente de L&D). Aquí se decide qué se construye y por qué. Las tres partes están implementadas: el diseño, el código y, en la tercera, los subflows, las pruebas y la página del reporte. Este documento recoge lo que cambió al hacerlas.

Los nombres de eventos, campos y tablas son los del BRIEFING: [`06b-data-pipelines.es.md`](../../docs/contexts/06b-data-pipelines.es.md).

---

## 1. Estado actual

### 1.1 Qué se captura

El backoffice emite 18 tipos de evento, definidos en el [plan de telemetría](../../docs/telemetry/telemetry-plan.md). Cuatro alimentan los KPIs de este pipeline:

| `event_type` | Cuándo se emite | KPI que alimenta |
| --- | --- | --- |
| `inbound_order_created` | Se guarda una entrada de material | Costo de material por oficina/programa |
| `outbound_order_created` | Se guarda una salida de material | Kits entregados |
| `stock_threshold_triggered` | Una salida deja el stock por debajo del mínimo, y antes no lo estaba | Frecuencia de escasez |
| `kit_cost_variance_detected` | El costo unitario de una entrada se desvía más de un 10 % de la media de ese material y proveedor | Frecuencia de variación de costo |

Los otros 14 no entran en la v1:

| Grupo | Eventos |
| --- | --- |
| Inventario | `direct_stock_edit_rejected` (obligatorio en telemetría, pero sin KPI en este reporte), `order_validation_failed`, `order_rejected` |
| Acceso | `login_succeeded`, `login_failed`, `session_expired` |
| Uso | `page_viewed`, `form_started`, `form_abandoned`, `list_filtered` |
| Rendimiento y errores | `page_load_recorded`, `web_vital_recorded`, `frontend_error_captured`, `api_request_failed` |

Los cuatro eventos del pipeline comparten estas propiedades: `order_id`, `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency`. `inbound_order_created` ya lleva además `unit_cost`, así que **el chequeo de esquema que pide el BRIEFING está cumplido** y no hay que ampliar ningún evento.

### 1.2 Dónde se almacena

Los eventos siguen este camino:

```text
backoffice · track()  →  POST /telemetry/events  →  public.telemetry_events (Supabase)
```

| Columna de `telemetry_events` | Tipo | Qué guarda |
| --- | --- | --- |
| `event_id` | `uuid`, clave primaria | El `eventId` del navegador |
| `event_type` | `varchar` | Tipo de evento |
| `timestamp` | `timestamptz` | Cuándo ocurrió, según el reloj del navegador |
| `received_at` | `timestamptz` | Cuándo llegó, según la API |
| `service` | `varchar` | Aplicación que lo emitió: `backoffice` |
| `user_id` · `session_id` | `uuid`, admiten nulo | Cuenta y sesión |
| `tags` | `jsonb` | Las propiedades del evento: `office`, `programme_id`, `unit_cost`… |

Cuatro hechos de esta tabla condicionan el diseño:

- **Solo crece.** La API inserta y nunca modifica ni borra. Si llega dos veces el mismo `event_id`, el segundo se descarta.
- **Un evento puede llegar tarde.** Por eso hay dos fechas: `timestamp` dice a qué semana pertenece y `received_at`, cuándo lo supimos.
- **Se validan los nombres de las propiedades, no sus valores.** `POST /telemetry/events` es pública y aceptaría un `unit_cost` negativo. El pipeline tiene que comprobar los valores antes de sumarlos.
- **Puede faltar algún evento.** Los emite el navegador, que descarta un lote tras tres reintentos fallidos. Una orden registrada sin pasar por el backoffice tampoco deja evento.

### 1.3 Qué responde ya el reporte técnico

`GET /telemetry/report` calcula cuatro métricas para ingeniería con [`services/telemetry/analysis.py`](../../services/telemetry/analysis.py), agrupadas por día UTC:

| Métrica | Pregunta que responde |
| --- | --- |
| `events_per_day` | ¿Cuánto se usa el sistema y qué eventos dominan? |
| `error_rate_by_type` | ¿Qué parte de los eventos son fallos técnicos? |
| `page_load_by_route` | ¿Qué pantallas cargan lentas? |
| `auth_failure_rate` | ¿Qué parte de los intentos de entrar falla? |

### 1.4 La brecha

La pregunta de negocio que nadie puede responder hoy es la de Laura:

> **Esta semana, ¿cuánto ha invertido cada oficina en el material de cada programa, y cuánto de ese material ha llegado a las personas que lo necesitan?**

El reporte técnico se acerca, pero no llega. `events_per_day` puede decir que el martes hubo 12 `inbound_order_created`. No dice de qué oficina, de qué programa ni por cuánto dinero.

| | Reporte técnico | Lo que necesita Laura |
| --- | --- | --- |
| **Pregunta** | ¿Funciona bien el sistema? | ¿Dónde se invierte en formación y llega el material? |
| **Lector** | Ingeniería, con cuenta de administrador | Laura y Elena, sin perfil técnico |
| **Agrupación** | Día UTC y tipo de evento, pantalla o fallo | `office` × `programme_id` × `week_start` |
| **Propiedades de negocio** | No lee `office`, `programme_id`, `unit_cost` ni `currency` | Son la base de los cuatro KPIs |
| **Resultado** | Se calcula al pedirlo y se guarda 60 s en caché | Queda guardado cada semana, listo el lunes por la mañana |
| **Si falla** | Se vuelve a pedir | Hay que saber qué corrida falló y poder repetirla sin duplicar cifras |

**Por qué hace falta un pipeline y no una quinta métrica en `analysis.py`:** el reporte semanal debe existir antes de que alguien lo pida, conservar las semanas anteriores y corregirse cuando llega un evento tarde. Eso exige una tabla propia, un horario y un registro de corridas. Además, el BRIEFING deja `analysis.py` y `GET /telemetry/report` fuera del alcance de este hito.

---

## 2. Diseño del pipeline

### 2.1 Propósito

> **Cada lunes por la mañana, el pipeline deja listo el Reporte Semanal de Desempeño por Oficina y Programa, para que Laura y Elena comparen Valencia y Miami en costo de material, kits entregados, frecuencia de escasez y frecuencia de variación de costo, calculados a partir de `inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered` y `kit_cost_variance_detected`.**

| KPI | Campo | Cómo se calcula | Evento |
| --- | --- | --- | --- |
| Costo de material por oficina/programa | `total_material_cost` | Suma de `quantity × unit_cost`, en la moneda de la oficina | `inbound_order_created` |
| Kits entregados | `kits_delivered_count` | Conteo de eventos | `outbound_order_created` |
| Frecuencia de escasez | `shortage_events_count` | Conteo de eventos | `stock_threshold_triggered` |
| Frecuencia de variación de costo | `cost_variance_events_count` | Conteo de eventos | `kit_cost_variance_detected` |

**Dos KPIs se leen con cuidado.** El BRIEFING los describe de una forma (sección 2) y define su campo de otra (sección 4). Se sigue la definición del campo:

- **`kits_delivered_count` cuenta órdenes de salida, no unidades.** Una salida de 5 kits suma 1.
- **`cost_variance_events_count` cuenta subidas y bajadas.** El evento salta con cualquier desviación de más del 10 %. El sentido está en `variance_pct`, por si la v2 quiere separarlos.

### 2.2 Extracción

| | |
| --- | --- |
| **Tabla de origen** | `public.telemetry_events`, en Supabase. Solo lectura |
| **Otras tablas** | Ninguna. Los cuatro eventos traen todo lo que piden los KPIs |
| **Formato** | Filas de Postgres, con las propiedades en la columna `tags` (JSONB) |
| **Cómo se actualiza el origen** | De forma continua: el backoffice envía un lote cada 10 s o cada 20 eventos |
| **Cuándo se extrae** | Una vez por semana, el lunes a las 05:00 UTC: 06:00 o 07:00 en Valencia, medianoche o la 01:00 en Miami |
| **Qué se extrae** | Semanas ISO completas y cerradas, de lunes 00:00 UTC a lunes 00:00 UTC. La semana en curso no se publica |

Consulta para una semana:

```sql
select event_id, event_type, "timestamp", received_at, tags
from public.telemetry_events
where event_type in (
    'inbound_order_created', 'outbound_order_created',
    'stock_threshold_triggered', 'kit_cost_variance_detected'
  )
  and "timestamp" >= :week_start
  and "timestamp" <  :week_end
  and received_at <= :received_until;
```

`user_id` y `session_id` no se piden: el reporte no habla de personas. `:received_until` es la hora a la que empezó la corrida (`started_at`), para que todas sus consultas vean los mismos eventos.

Forma de una fila de `inbound_order_created`:

```json
{
  "event_id": "7d0c5c5e-3a0e-4a55-9d57-0f6f1c1b2a10",
  "event_type": "inbound_order_created",
  "timestamp": "2026-07-14T09:12:30Z",
  "received_at": "2026-07-14T09:12:38Z",
  "tags": {
    "order_id": 41,
    "office": "valencia",
    "product_id": 7,
    "product_category": "training_kit",
    "programme_id": "b2b-sales",
    "quantity": 20,
    "currency": "EUR",
    "unit_cost": 12.50
  }
}
```

Los otros tres eventos traen las mismas propiedades sin `unit_cost`, salvo `kit_cost_variance_detected`, que también lo lleva. Sus campos adicionales (`exit_type`, `stock_after`, `variance_pct`…) no se usan en la v1.

### 2.3 Flujo de datos

```mermaid
flowchart TD
    source[("public.telemetry_events<br/>solo lectura")]
    runs[("reporting.pipeline_runs")]
    target[("reporting.weekly_office_program_performance")]
    api["GET /reporting/weekly-office-program-performance"]
    readers["Laura y Elena"]

    subgraph pipeline["data/pipelines/"]
        weeks["0 · Elegir semanas<br/>resolve_weeks"]
        extract["1 · Extracción<br/>extract_weekly_inventory_events"]
        transform["2 · Transformación<br/>calculate_office_programme_kpis"]
        load["3 · Carga<br/>load_weekly_office_program_performance"]
    end

    runs -->|"hasta dónde llegó la última corrida"| weeks
    source -->|"semanas con eventos nuevos"| weeks
    weeks -->|"week_start"| extract
    source -->|"los 4 eventos de esa semana"| extract
    extract -->|"eventos crudos"| transform
    transform -->|"una fila por office y programme_id"| load
    load -->|"upsert"| target
    load -->|"resultado de la corrida"| runs
    target --> api --> readers
```

| Etapa | Entra | Sale | Qué no hace |
| --- | --- | --- | --- |
| **Extracción** | `week_start` y `received_until` | Los eventos crudos de esa semana | No filtra valores ni calcula |
| **Transformación** | Eventos crudos | Una fila por `office` × `programme_id`, y el recuento de descartados | No toca la base de datos, así que se prueba sin ella |
| **Carga** | Filas calculadas | La semana guardada en `reporting` | No calcula ni corrige cifras |

La transformación sigue este orden:

1. **Validar.** Se descarta y se cuenta el evento que incumpla alguna regla: `office` es `valencia` o `miami`; `currency` es la de esa oficina (`EUR` en Valencia, `USD` en Miami); `programme_id` no está vacío; `order_id` y `quantity` son enteros de 1 o más; `unit_cost` es mayor que 0 en las entradas; `timestamp` no va más de 5 minutos por delante de `received_at` ni más de 7 días por detrás.
2. **Quitar duplicados** por `event_type` y `order_id`. Se conserva el primero que llegó.
3. **Calcular** `quantity × unit_cost` en decimal exacto, no en coma flotante, porque es dinero.
4. **Agrupar** por `office` × `programme_id` y sumar o contar. Si un grupo tuvo actividad pero no de cierto tipo, ese campo vale 0.

Una combinación sin ningún evento en la semana no tiene fila. La moneda sale de la oficina, así que una fila nunca mezcla `EUR` y `USD`.

**Ejemplo.** Valencia, programa `b2b-sales`, semana del 13/07/2026: una entrada de 20 unidades a 12,50 €, otra de 10 a 14,00 €, tres salidas y un aviso de variación de costo.

| `total_material_cost` | `kits_delivered_count` | `shortage_events_count` | `cost_variance_events_count` | `currency` |
| --- | --- | --- | --- | --- |
| 390.00 | 3 | 0 | 1 | EUR |

### 2.4 Registros que ya existen: cómo se actualizan sin duplicar

`telemetry_events` no modifica filas, pero **el resultado de una semana sí cambia** cuando llega un evento tarde. La unidad de trabajo es la semana entera: nunca se suma un evento suelto a una fila ya guardada, porque repetir la corrida lo sumaría dos veces.

| Problema | Mecanismo |
| --- | --- |
| **El mismo evento llega dos veces** | Ya lo resuelve la ingesta: `event_id` es la clave primaria y el repetido se descarta |
| **La misma orden llega con dos `event_id`** | La transformación se queda con uno por `event_type` y `order_id` |
| **Llega un evento de una semana ya publicada** | Tabla de control: `pipeline_runs.received_until` guarda hasta qué `received_at` leyó cada corrida completada. La siguiente busca eventos recibidos desde entonces, mira a qué semanas pertenecen y las recalcula enteras |
| **La semana ya tiene filas en el destino** | Upsert sobre `unique (office, programme_id, week_start)` |
| **Una fila deja de tener eventos válidos**, por ejemplo tras corregir una regla de validación | Se borra en la misma transacción que el upsert, que por sí solo la dejaría con la cifra antigua |

Así se eligen las semanas en `resolve_weeks`:

```sql
select distinct date_trunc('week', "timestamp" at time zone 'UTC')::date as week_start
from public.telemetry_events
where event_type in (
    'inbound_order_created', 'outbound_order_created',
    'stock_threshold_triggered', 'kit_cost_variance_detected'
  )
  and received_at >  :last_received_until - interval '10 minutes'
  and received_at <= :received_until
  and received_at - "timestamp" <= interval '7 days'
  and "timestamp" <  :current_week_start;
```

- **La última semana cerrada se añade siempre**, aunque no tenga eventos nuevos.
- **Los 10 minutos de margen** cubren un evento que recibió su hora antes de la corrida y se guardó después. Releerlo no duplica nada, porque la semana se recalcula entera.
- **El plazo de 7 días** es el mismo de la validación. `POST /telemetry/events` es pública: sin este filtro, un evento con fecha de hace tres años haría recalcular una semana cuyos eventos ya se han borrado.
- **La primera corrida no tiene marca anterior**, así que solo calcula la última semana cerrada. El histórico se calcula con `backfill_weekly_performance`.
- **Si un lunes no hubo corrida, la siguiente lo recupera sola:** las semanas pendientes siguen teniendo eventos posteriores a la última marca.
- **Una corrida manual de una semana concreta no mueve la marca.** Guarda `received_until` vacío. Si la moviera, la programada se saltaría eventos de otras semanas.

Y así se guardan:

```sql
insert into reporting.weekly_office_program_performance as destination (
  office, programme_id, week_start, total_material_cost, kits_delivered_count,
  shortage_events_count, cost_variance_events_count, currency
)
values (
  :office, :programme_id, :week_start, :total_material_cost, :kits_delivered_count,
  :shortage_events_count, :cost_variance_events_count, :currency
)
on conflict (office, programme_id, week_start) do update set
  total_material_cost        = excluded.total_material_cost,
  kits_delivered_count       = excluded.kits_delivered_count,
  shortage_events_count      = excluded.shortage_events_count,
  cost_variance_events_count = excluded.cost_variance_events_count,
  currency                   = excluded.currency,
  computed_at                = now();
```

**Freno de seguridad:** si la extracción no trae ningún evento y la semana ya tenía filas, la corrida falla sin tocar nada. Un origen vacío donde antes había datos es una avería o eventos borrados al cumplir su plazo de conservación (24 meses), no una semana sin actividad.

### 2.5 Destino

Todo lo que escribe el pipeline va al esquema nuevo `reporting`. `telemetry_events`, `services/telemetry/analysis.py` y `GET /telemetry/report` no se tocan.

| Tabla | Qué guarda | Quién la define |
| --- | --- | --- |
| `reporting.weekly_office_program_performance` | Los cuatro KPIs, por oficina, programa y semana | El BRIEFING |
| `reporting.pipeline_runs` | Una fila por corrida: cuándo, qué semanas y cómo acabó | Este diseño, en la [sección 3](#3-resiliencia) |

```sql
create schema if not exists reporting;

create table reporting.weekly_office_program_performance (
  id uuid primary key default gen_random_uuid(),
  office text not null,
  programme_id text not null,
  week_start date not null,
  total_material_cost numeric not null default 0,
  kits_delivered_count integer not null default 0,
  shortage_events_count integer not null default 0,
  cost_variance_events_count integer not null default 0,
  currency text not null,
  computed_at timestamptz not null default now(),
  unique (office, programme_id, week_start)
);

-- Como en las demás tablas: la API web de Supabase no debe publicar los costos.
alter table reporting.weekly_office_program_performance enable row level security;
```

El resultado se consulta desde un módulo nuevo, `services/reporting/`:

| Endpoint | Para qué |
| --- | --- |
| `GET /reporting/weekly-office-program-performance` | Los KPIs de una semana |
| `GET /reporting/pipeline-runs/latest` | Estado de la última corrida |
| `POST /reporting/pipeline-runs` | Lanzar una corrida a mano |

### 2.6 Límites conocidos de la v1

- **El reporte cuenta lo que la telemetría capturó.** Una orden cuyo evento se perdió no aparece ([sección 1.2](#12-dónde-se-almacena)).
- **Desarrollo y producción comparten la misma base de datos**, y los eventos no dicen de cuál vienen. Los de las pruebas entran en las cifras.
- **El material de oficina queda fuera**, porque sus órdenes no emiten estos eventos. El costo es el del material de formación e incorporación, no todo el gasto de la oficina.

---

## 3. Resiliencia

### 3.1 Idempotencia: qué pasa en la segunda corrida

Repetir una corrida deja el mismo resultado que hacerla una vez. Lo garantizan tres reglas:

1. **Se recalcula la semana entera** desde `telemetry_events`, sin partir de lo ya guardado.
2. **La carga de cada semana es una sola transacción:** el upsert de todas sus filas y el borrado de las sobrantes entran juntos o no entra nada.
3. **Cada semana se anota en `pipeline_runs` dentro de esa misma transacción**, con sus recuentos. Así el registro nunca dice que guardó algo que no guardó, ni al revés. La fase y los fallos se escriben aparte: dentro, el fallo desharía también su propia anotación.

**Ejemplo.** Lunes 20/07/2026, 05:00 UTC. La semana del 13/07 tiene 22 filas y la conexión se corta tras escribir 14.

| Momento | `weekly_office_program_performance` | `pipeline_runs` |
| --- | --- | --- |
| Primera corrida, antes de la carga | Sin filas del 13/07 | Corrida A: `running`, fase `load` |
| La conexión se corta en la fila 14 | Postgres deshace las 14: **sigue sin filas del 13/07**, nunca se ve media semana | Corrida A: `failed`, fase `load`, con su error. `received_until` no se guarda |
| Segunda corrida | Vuelve a extraer y calcular la semana, y escribe las **22** | Corrida B: `completed`, con su `received_until` |
| Tercera corrida, por error | Las mismas 22 filas con las mismas cifras. Solo cambia `computed_at` | Corrida C: `completed` |

Si entre la primera y la segunda llegó un evento tarde, la segunda lo incluye. Las cifras cambian porque cambió el origen, no por repetir.

Según dónde falle:

| Fallo | Qué queda guardado | Qué hace la siguiente corrida |
| --- | --- | --- |
| En la extracción o la transformación | Nada nuevo en el destino | Empieza de cero |
| En la carga | Nada de esa semana. Si ya estaba publicada, conserva las cifras anteriores | Recalcula la semana |
| En la segunda de tres semanas | La primera, completa y correcta | Recalcula las tres: la marca no avanzó |
| Tras guardar los datos y antes de anotar `completed` | Los datos correctos, y la corrida en `running` | Escribe las mismas cifras encima |

### 3.2 Reintentos y corridas a la vez

- **Fallo pasajero**, como un corte de conexión: cada etapa que toca la base de datos se reintenta 3 veces, a los 30 s, 2 min y 5 min. Un error en los datos o en el código no se reintenta, porque volvería a fallar igual.
- **Solo una corrida a la vez.** Un índice único parcial impide que haya dos filas en `running` para el mismo pipeline. Si alguien lanza una a mano mientras corre la del lunes, la segunda no empieza y se le avisa. No se usa un *advisory lock* de sesión porque el *transaction pooler* de Supabase puede repartir una misma sesión entre varias conexiones.
- **Una corrida que murió no bloquea para siempre.** El pipeline tiene un máximo de 20 minutos. Si al empezar una corrida hay otra en `running` desde hace más de 30, se marca como `failed` con el error `abandoned` y se sigue.
- **Y si en realidad seguía viva, ya no puede escribir.** Al guardar una semana, la carga comprueba que su corrida sigue en `running`. Si no, se deshace entera.

### 3.3 Registro de ejecución

Una fila por corrida en `reporting.pipeline_runs`. Se crea al empezar, no al acabar: si el proceso muere, queda el rastro.

| Campo | Tipo | Por qué está |
| --- | --- | --- |
| `run_id` | `uuid`, clave primaria | Identifica la corrida en los logs, en Prefect y en la respuesta del disparo manual. Si no se indica otro, es el id de la corrida en Prefect |
| `pipeline_name` | `text` | Permite usar la misma tabla para futuros pipelines, como sugiere el BRIEFING |
| `trigger` | `text`: `schedule`, `manual` | Distingue la corrida del lunes de la que lanzó una persona. Si falta la del lunes, falla el horario |
| `requested_week_start` | `date`, admite nulo | La semana pedida a mano. Nulo si la corrida eligió las semanas |
| `weeks` | `date[]` | Qué semanas se han guardado. Cada una se anota al terminar su carga. Dice qué corrida cambió una cifra ya publicada |
| `status` | `text`: `running`, `completed`, `failed` | Lo primero que se mira. Es también el cerrojo que evita dos corridas a la vez |
| `phase` | `text`: `resolve_weeks`, `extract`, `transform`, `load` | Última fase iniciada. Dice dónde buscar el fallo |
| `started_at` | `timestamptz` | Fija el corte de lectura y permite detectar una corrida abandonada o un lunes sin corrida |
| `finished_at` | `timestamptz`, admite nulo | Con `started_at` da la duración. Nulo mientras corre |
| `received_until` | `timestamptz`, admite nulo | La marca de avance de la [sección 2.4](#24-registros-que-ya-existen-cómo-se-actualizan-sin-duplicar). Solo la guarda una corrida completada que no pidió una semana concreta |
| `source_events_total` | `integer` | Eventos de **cualquier** tipo en esas semanas. Separa «no hubo órdenes» de «la telemetría no funcionaba» |
| `records_extracted` | `integer` | Eventos leídos de los cuatro tipos |
| `records_rejected` | `integer` | Eventos descartados por la validación. Si sube, algo cambió en el origen |
| `rejected_reasons` | `jsonb` | Descartados por regla, como `{"currency_mismatch": 2}`. Evita tener que repetir la corrida para saber por qué |
| `records_duplicated` | `integer` | Repetidos que se quitaron. Con él cuadran las cuentas: leídos = válidos + descartados + repetidos |
| `records_loaded` | `integer` | Filas escritas en el destino |
| `error_message` | `text`, admite nulo | Tipo de error y mensaje, sin valores de las consultas ni credenciales |

```sql
create table reporting.pipeline_runs (
  run_id uuid primary key default gen_random_uuid(),
  pipeline_name text not null,
  trigger text not null check (trigger in ('schedule', 'manual')),
  requested_week_start date,
  weeks date[] not null default '{}',
  status text not null default 'running' check (status in ('running', 'completed', 'failed')),
  phase text not null default 'resolve_weeks'
    check (phase in ('resolve_weeks', 'extract', 'transform', 'load')),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  received_until timestamptz,
  source_events_total integer not null default 0,
  records_extracted integer not null default 0,
  records_rejected integer not null default 0,
  rejected_reasons jsonb not null default '{}',
  records_duplicated integer not null default 0,
  records_loaded integer not null default 0,
  error_message text
);

-- El cerrojo: como mucho una corrida en marcha por pipeline.
create unique index one_running_per_pipeline
  on reporting.pipeline_runs (pipeline_name) where status = 'running';

alter table reporting.pipeline_runs enable row level security;
```

### 3.4 Cuándo hay que avisar

| Señal | Qué significa |
| --- | --- |
| La última corrida está en `failed` | El reporte del lunes no está al día. Las cifras anteriores siguen disponibles |
| Han pasado más de 8 días desde la última `completed` con `received_until` | El horario no se está ejecutando. Un pipeline parado no da ningún error: hay que buscar la ausencia. Una corrida a mano de una sola semana no cuenta, porque taparía el aviso |
| `source_events_total` es 0 | La telemetría no captura. Un reporte vacío no querría decir que no hubo actividad |
| `records_rejected` supera el 5 % de `records_extracted` | Llegan datos que no cumplen el contrato |

La primera señal ya se ve en la página del reporte ([sección 6](#observabilidad)). Las otras tres hay que consultarlas a mano.

Si Supabase no responde, tampoco se puede escribir en `pipeline_runs`. En ese caso el fallo queda en Prefect y la regla de los 8 días lo acaba mostrando.

---

## 4. Orquestación con Prefect

Prefect pone el horario, los reintentos y el estado de cada etapa. Las cifras no dependen de él: cada task llama a una función normal de Python, que se puede probar sin Prefect.

### 4.1 Flows

| Flow | Parámetros | Cuándo corre | Qué hace |
| --- | --- | --- | --- |
| `weekly_office_program_performance` (principal) | `week_start` y `run_id`, los dos opcionales | Lunes a las 05:00 UTC (cron `0 5 * * 1`), o a mano | Sin `week_start`, calcula la última semana cerrada y las que tengan eventos tardíos. Con él, solo esa semana |
| `backfill_weekly_performance` | `from_week`, `to_week` | Solo a mano | Llama al flow principal una vez por semana del rango, en orden. Sirve para recalcular el histórico tras cambiar una regla. Si una falla, sigue con las demás y al final dice cuáles faltan. Rechaza semanas de hace más de 24 meses, porque sus eventos ya se habrán borrado |

El flow principal procesa las semanas de una en una y, por cada una, llama a un **subflow por etapa**. No contiene la lógica de ninguna: solo el orden.

| Subflow | Etapa | Entra | Sale |
| --- | --- | --- | --- |
| `extract_weekly_inventory_events` | **Extracción** | `week_start`, `received_until` | Los eventos crudos y el total de eventos de la semana |
| `calculate_office_programme_kpis` | **Transformación** | Los eventos crudos | Una fila por `office` × `programme_id` y los recuentos |
| `load_weekly_office_program_performance` | **Carga** | `run_id`, `week_start`, las filas, el total de eventos | Cuántas filas ha guardado |
| `export_weekly_validation_snapshot` | Validación (**opcional**) | `week_start`, las filas, los recuentos | El archivo de `data/eval/`. Se llama con `return_state=True`: si falla, el flow sigue |

- **Cada subflow se puede lanzar solo**, porque todo le llega por parámetro. La carga pide además el `run_id` de una corrida en marcha: sin ella no escribe, y así dos corridas no cargan a la vez.
- **Un subflow por etapa y no uno por semana.** El diseño inicial proponía un único `process_week`. Por etapas, Prefect enseña en cuál falló, y cada una se puede probar o reutilizar por separado.
- **Entre subflows viaja el estado de Prefect, no los datos.** Prefect guarda en su base de datos los parámetros de cada subflow, con un máximo de 512 KB. Con los datos dentro guardaría los costos y fallaría en una semana con muchos eventos. Con el estado solo anota `<State>`. Al lanzar un subflow suelto con los datos en la mano sí se aplican el guardado y el límite.
- **Los subflows que reciben datos llevan `validate_parameters=False`.** Al validar, Prefect busca `{"$ref": …}` dentro de los parámetros e intenta cargar el block al que apunta. Como `POST /telemetry/events` es pública, un solo evento con ese valor detendría la corrida. Los valores los comprueba la transformación.

### 4.2 Tasks

| Orden | Task | Dónde corre | Qué hace | Reintentos |
| --- | --- | --- | --- | --- |
| 1 | `start_run` | Flow principal | Cierra la corrida abandonada, si la hay, y crea la fila `running`, que hace de cerrojo | Sí |
| 2 | `resolve_weeks` | Flow principal | Decide qué semanas toca calcular | Sí |
| — | `set_run_phase` | Flow principal, antes de cada etapa | Anota en qué etapa va la corrida | Sí |
| 3 | `extract_inventory_events` | **Extracción** | Lee los cuatro eventos de una semana y cuenta el total de eventos | Sí |
| 4 | `validate_inventory_orders` | **Transformación** | Descarta los eventos que incumplen una regla y las órdenes repetidas | No |
| 5 | `calculate_total_material_cost` | **Transformación** | KPI «Costo de material por oficina/programa» | No |
| 6 | `count_kits_delivered` | **Transformación** | KPI «Kits entregados» | No |
| 7 | `count_shortage_events` | **Transformación** | KPI «Frecuencia de escasez» | No |
| 8 | `count_cost_variance_events` | **Transformación** | KPI «Frecuencia de variación de costo» | No |
| 9 | `build_office_programme_rows` | **Transformación** | Junta los cuatro KPIs en una fila por `office` × `programme_id` | No |
| 10 | `load_weekly_performance` | **Carga** | Upsert, borrado de sobrantes y anotación de la semana, en una transacción | Sí |
| 11 | `export_validation_snapshot` | Validación (**opcional**) | Guarda en `data/eval/` un resumen de la semana, sin costos, para revisarla sin entrar en la base de datos | No |
| 12 | `finish_run` | Flow principal | Anota `completed` y la marca de avance. Los recuentos ya los sumó cada carga | Sí |

- **La transformación no se reintenta:** con los mismos datos fallaría igual.
- **Los reintentos son 3, a los 30 s, 2 min y 5 min**, y solo ante errores de conexión, con la excepción del cerrojo que se explica abajo. Se configuran con `retries`, `retry_delay_seconds` y `retry_condition_fn`.
- **Repetir `start_run` no crea dos filas:** usa siempre el mismo `run_id`. Si esa fila ya está cerrada, por ejemplo porque se dio por abandonada mientras esperaba, la corrida se detiene.
- **Si la corrida del lunes encuentra el cerrojo ocupado, espera** con esos mismos reintentos, unos 7 minutos en total. Si sigue ocupado, queda en `Failed` en Prefect y no crea fila. Una corrida a mano se rechaza al momento.
- **Solo `validate_inventory_orders` tiene caché, de 1 hora.** Así, relanzar la corrida tras un fallo en la carga no repite la parte costosa, que es revisar todos los eventos. Los KPIs son sumas en memoria: leer su resultado guardado costaría más que repetirlas. La clave es el contenido de los eventos más el código de `transform.py`: un evento tardío o una regla corregida dan otra clave, y se recalcula.
- **La extracción y la carga no llevan caché.** Una extracción en caché ignoraría los eventos tardíos, y una carga en caché daría por escrito algo que quizá ya no está.
- **El resultado en caché incluye costos.** Queda en `$PREFECT_HOME/storage`, en la máquina del pipeline y fuera del repositorio. Al caducar deja de usarse, pero **Prefect no borra el archivo**: esa carpeta se protege como la base de datos y se vacía de vez en cuando.

### 4.3 Estados

| Estado en Prefect | Cuándo aparece | `pipeline_runs.status` |
| --- | --- | --- |
| `Scheduled` · `Pending` | La corrida espera su hora o a que el proceso la recoja | Sin fila, salvo si se lanzó a mano: entonces ya está en `running` |
| `Late` | Pasó su hora y nadie la ha recogido: el proceso está parado | Sin fila, con la misma salvedad |
| `Running` | Una etapa está trabajando | `running`, con su `phase` |
| `AwaitingRetry` · `Retrying` | Un corte de conexión, a la espera del siguiente intento | `running` |
| `Completed` | Todas las semanas se han guardado | `completed` |
| `Failed` | Error de datos o de código, o reintentos agotados | `failed`, con `error_message` |
| `TimedOut` | Superó los 20 minutos. Si hay una consulta en curso, se corta cuando esta vuelve. **Prefect no aplica este límite en Windows**: ahí solo queda el cierre a los 30 minutos | `failed` |
| `Cancelled` | Alguien la detiene a mano | `failed`, con el error `cancelled` |
| `Crashed` | Se cayó el proceso o el contenedor | `failed` si llega a anotarlo. Si no, sigue en `running` hasta que la siguiente corrida lo marque como abandonado |

El fallo lo anotan los *hooks* `on_failure`, `on_cancellation` y `on_crashed` del flow. Así se registra igual, falle la task que falle.

**Por qué hay dos registros.** Prefect guarda el detalle técnico: cada task, sus reintentos y sus logs. `reporting.pipeline_runs` guarda lo que necesita el negocio: semanas, recuentos y marca de avance. `services/reporting/` solo lee el segundo, así que el reporte se puede consultar aunque Prefect esté apagado.

### 4.4 Frecuencia y comando

**Cada lunes a las 05:00 UTC.** El reporte es semanal y la semana cierra el lunes a las 00:00 UTC. Las cinco horas dejan entrar los eventos retrasados, y el resultado está listo antes de que abra Valencia. Más a menudo no aportaría nada: la semana en curso no se publica.

Desde la raíz del repositorio:

```bash
# La última semana cerrada, más las que tengan eventos tardíos
uv run --project data/pipelines python data/pipelines/pipeline.py
```

| Opción | Qué hace |
| --- | --- |
| `--week 2026-07-13` | Solo esa semana. Se indica por su lunes |
| `--from-week 2026-06-01 --to-week 2026-07-13` | Recalcula el histórico, semana a semana |
| `--serve` | Se queda en marcha y lanza la corrida cada lunes. Necesita un servidor de Prefect en `PREFECT_API_URL` |

- **Código de salida:** 0 si va bien, 1 si la corrida falla y 2 si las opciones no son válidas.
- **Si el proceso está parado un lunes**, la corrida queda pendiente en Prefect y sale en cuanto vuelve.
- **El servidor de Prefect necesita Python 3.13.** Con una versión anterior, la 3.9.9 no programa ninguna corrida (`tzinfo must be of type ZoneInfo`) y solo se ve en su log. La versión está fijada en `.python-version`.

La primera vez hay que crear las tablas y registrar la conexión: los pasos están en el [README](./README.es.md).

### 4.5 Configuración y credenciales

| Qué | Dónde | Por qué |
| --- | --- | --- |
| Conexión a Supabase | Block `SqlAlchemyConnector` llamado `nexova-supabase`, del paquete `prefect-sqlalchemy` | Prefect cifra la contraseña y no la enseña en su interfaz. El código solo conoce el nombre del block |
| Usuario de esa conexión | **Hoy, el mismo que la API.** Se creará uno propio al activar el pipeline en un servidor: en Postgres, con lectura en `telemetry_events` y escritura solo en `reporting` | Con el propio, el modo «solo lectura» lo impondría la base de datos. Hoy depende del código, que solo hace `SELECT` sobre `telemetry_events`. Como no sería dueño de las tablas, necesitaría permiso explícito en RLS |
| Horario | En el *deployment* del flow | Se cambia sin tocar los cálculos |
| Monedas por oficina, reintentos y límites | Constantes en el código | No son secretos, y cambiarlos debe pasar por una revisión |

Ninguna credencial va en el repositorio ni en los parámetros de un flow, que se ven en la interfaz de Prefect.

### 4.6 Decisiones de la parte 2

- **La versión de Prefect: decidida.** La **3.9.9**, con `fastapi` 0.165.2 también en la API. Prefect 3.9.9 exige la 0.165, y ninguna versión arranca su servidor con la 0.162.0 que tenía la API: la 3.8.8, propuesta al principio, se instala pero falla con `Body() got an unexpected keyword argument 'min_items'`. Las 503 pruebas de la API pasan con la nueva (27/12/2026).
- **Dónde corre: implementado, sin desplegar.** Dos contenedores junto a la API: `prefect`, el servidor, y `pipelines`, el proceso con `--serve`. Solo arrancan con `docker compose --profile pipeline up`, y no publican ningún puerto porque la interfaz de Prefect no pide contraseña. Es software libre, sin cuota.
- **Memoria.** Entre los dos ocupan unos 400 MiB: 250 el servidor y hasta 150 el proceso. **Decidido: no se activa en el VPS actual.** Medido el 27/12/2026, tiene 957 MiB en total y 241 disponibles, con 506 ya en swap. El pipeline se lanza a mano con el comando de la [sección 4.4](#44-frecuencia-y-comando) hasta que haya un servidor con 2 GB o más.
- **El horario: probado el 27/12/2026** en contenedores, con una base de datos de prueba. `--serve` registra el lunes a las 05:00 UTC y completa tanto la corrida pedida a mano como la que lanza el horario, probada con un cron de cada minuto.
- **Por dónde llegan los avisos: decidido.** Por ahora, solo en la página del reporte. Mientras el pipeline se lance a mano, quien lo lanza ve el fallo en la terminal. Al activar el horario hará falta un correo, porque nadie estará mirando ([sección 3.4](#34-cuándo-hay-que-avisar)).

---

## 5. Integración con la API

### 5.1 Quién importa a quién

```text
services/api/  →  services/reporting/  →  data/pipelines/business_performance/  →  Supabase
(monta el router)  (HTTP: valida y responde)  (cálculos, consultas y flows)
```

Las flechas van en una sola dirección: `data/pipelines/` no importa nada de `services/`, así que el pipeline funciona aunque la API esté parada. `services/reporting/` no contiene SQL ni cálculos.

El punto de entrada es `data/pipelines/pipeline.py`: los flows, los subflows y las tasks de la [sección 4](#4-orquestación-con-prefect), que llaman a los archivos de esta tabla.

| Archivo de `data/pipelines/business_performance/` | Qué contiene |
| --- | --- |
| `weeks.py` | Las semanas ISO: cuál es la última cerrada y si se puede calcular la pedida |
| `resolve.py` | Qué semanas calcula una corrida: la última cerrada y las que tienen eventos tardíos |
| `database.py` | La conexión, a partir del block de Prefect |
| `extract.py` · `transform.py` · `load.py` | Las tres etapas, como funciones normales, sin Prefect |
| `snapshot.py` | El resumen de validación, un archivo por semana en `data/eval/` |
| `runs.py` | Crear, cerrar y consultar corridas en `pipeline_runs` |
| `queries.py` | Leer el resultado ya calculado |
| `trigger.py` | Pedir a Prefect una corrida a mano |

`transform.py` no va en `data/process/`, reservada a transformaciones reutilizables: sus reglas solo sirven para este reporte. Si otro pipeline las necesita, se mueven.

### 5.2 Endpoints

| Endpoint de `services/reporting/` | Importa de `data/pipelines/` | Qué hace esa función |
| --- | --- | --- |
| `GET /reporting/weekly-office-program-performance` | `queries.get_weekly_performance(connection, week_start)` | Lee las filas de una semana. Nunca calcula |
| `GET /reporting/pipeline-runs/latest` | `runs.get_latest_run(connection)` | Lee la última fila de `pipeline_runs` |
| `POST /reporting/pipeline-runs` | `trigger.request_manual_run(session, week_start)` | Crea la corrida y lanza el flow `weekly_office_program_performance` sin esperar a que acabe |

**`GET /reporting/weekly-office-program-performance`**

- `week_start` es opcional. Por defecto, la semana calculada más reciente.
- Responde con la forma exacta del BRIEFING: `week_start` y `entries`. `total_material_cost` sale como número, no como texto.

| Código | Cuándo |
| --- | --- |
| 200 | La semana está calculada. `entries` va vacía si no hubo actividad |
| 404 | La semana no se ha calculado nunca. Así «sin actividad» y «sin calcular» no se confunden |
| 422 | `week_start` no es una fecha o no es lunes |

Una semana cuenta como calculada si aparece en `weeks` de alguna corrida: ese campo solo se rellena cuando la semana ya está guardada.

**`GET /reporting/pipeline-runs/latest`**

- Devuelve `run_id`, `trigger`, `requested_week_start`, `weeks`, `status`, `phase`, `started_at`, `finished_at`, los recuentos y `error_message`.
- Responde 404 si no ha habido ninguna corrida.

**`POST /reporting/pipeline-runs`**

- El cuerpo es opcional: `{"week_start": "2026-07-13"}`. Sin él, hace lo mismo que la corrida del lunes.
- La fila `running` se crea **antes** de llamar a Prefect, cerrando primero la corrida abandonada, si la hay. Así el cerrojo actúa al momento y la respuesta ya lleva el `run_id`, que viaja al flow como parámetro.
- La llamada a Prefect es `run_deployment(..., timeout=0, idempotency_key=run_id)`: vuelve enseguida y, si se repite, no lanza dos corridas.

| Código | Cuándo |
| --- | --- |
| 202 | Corrida aceptada. Devuelve el `run_id`; el resultado se consulta en `/latest` |
| 409 | Ya hay otra corrida en marcha. Devuelve su `run_id` |
| 422 | `week_start` no es lunes, la semana no ha terminado o tiene más de 24 meses |
| 503 | Prefect no responde. La fila se cierra como `failed` para no dejar el cerrojo puesto. Puede tardar unos 17 s: Prefect reintenta la conexión antes de rendirse |

**Límite conocido:** si el servidor de Prefect responde pero el proceso con `--serve` está parado, la respuesta es 202 y la fila se queda en `running` hasta que el proceso vuelva. Pasados 30 minutos, la siguiente corrida la cierra como abandonada.

### 5.3 Acceso y montaje

- **Los tres endpoints piden una cuenta de administrador**, igual que `GET /telemetry/report`: muestran costos, y hoy no existe otro rol. Laura y Elena necesitarían una cuenta así o un rol de solo lectura. **Está por decidir**, porque el BRIEFING no lo dice.
- **El candado lo pone `services/api/`** al montar el router. Así `services/reporting/` no tiene que importar nada de la API.
- **Los dos paquetes nuevos se instalan en la API** como ya se hace con `services/telemetry/`. La imagen de Docker recibe `data/pipelines/` como contexto adicional.

---

## 6. Preguntas guía

Los ejemplos del enunciado son diarios. Aquí la ventana es la semana ISO, como fija el BRIEFING.

### Idempotencia

**Duplicados en el origen.** Se quitan en dos capas:

- **Ingesta:** `event_id` es la clave primaria de `telemetry_events` y el repetido se ignora. El segundo envío no crea fila, aunque llegue 300 ms después.
- **Transformación:** si la misma orden llega con dos `event_id` distintos, se conserva uno por `event_type` y `order_id`.

Un doble clic que cree dos órdenes distintas no es un duplicado para el pipeline: son dos órdenes en el inventario. Evitarlo es tarea del formulario.

**Reintento después de un fallo.** Si la carga muere en la fila 847 de 1.412, Postgres deshace las 847, porque la semana entera va en una transacción. La siguiente corrida recalcula y escribe las 1.412 con un upsert, igual que una corrida limpia ([sección 3.1](#31-idempotencia-qué-pasa-en-la-segunda-corrida)).

**Eventos tardíos.** La siguiente corrida ve que llegó un evento después de `received_until`, mira a qué semana pertenece y la recalcula entera. No suma nada encima, así que no infla la cifra. Que la semana cambió queda en `weeks` de la nueva corrida: la última corrida que la incluye es la vigente e invalida a las anteriores. La v1 guarda qué corrida la cambió, pero no la cifra antigua ([sección 2.4](#24-registros-que-ya-existen-cómo-se-actualizan-sin-duplicar)).

### Observabilidad

**Silencio o ausencia real.** Se distinguen con tres señales:

| Situación | Qué se ve |
| --- | --- |
| No hubo órdenes | Corrida `completed`, `records_extracted` = 0 y `source_events_total` mayor que 0: la gente usó el backoffice |
| La captura falló | Corrida `completed` y `source_events_total` = 0 |
| El pipeline no corrió | Ninguna corrida `completed` con `received_until` en más de 8 días |

`source_events_total` hace de latido, pero solo por semana: no detecta una hora perdida, como la del ejemplo. Para eso haría falta un evento periódico que emita el sistema aunque nadie lo use. Queda fuera de la v1 porque amplía la captura.

**Mejora implementada en la parte 3: el reporte avisa si su último cálculo falló.** Si la última corrida está en `failed`, la página `/reporting` del backoffice lo dice encima de las cifras, con la fecha del intento.

| | |
| --- | --- |
| **Pregunta que responde** | «Silencio o ausencia real», llevada a quien lee el reporte: ¿no hay cifras nuevas porque no hubo actividad o porque el cálculo falló? |
| **Por qué esta primero** | Sin ella, tras un fallo la página enseña la semana anterior como la más reciente y nadie nota que falta una. Laura decidiría con cifras viejas sin saberlo. Y costaba poco: el dato ya lo daba `GET /reporting/pipeline-runs/latest` |
| **Qué no cubre** | Solo se ve al abrir la página: no manda ningún mensaje. Tampoco detecta que el pipeline lleve más de 8 días parado, ni las otras dos señales de la [sección 3.4](#34-cuándo-hay-que-avisar) |

El aviso no enseña `error_message`, que es para el equipo técnico. Si la consulta de la última corrida falla, el reporte se ve igual, sin aviso.

**Trazabilidad.** El camino se reconstruye hacia atrás: fila del reporte → `week_start` → corrida que la calculó (`run_id`) → eventos de esa semana recibidos hasta el inicio de esa corrida → `event_id` y `order_id` de cada uno.

Para saber si un pico es real se comparan las dos fechas. Si los eventos ocurrieron repartidos (`timestamp`) y llegaron juntos (`received_at`), fue un envío acumulado. La API pone el mismo `received_at` a todo un lote, así que cada lote se reconoce.

El `requestId` que manda el backoffice **no se guarda** hoy en `telemetry_events`. Por eso no se puede cruzar un evento con el log de su petición. Es una mejora de la captura, no de este pipeline.

**Crecimiento o pérdida de datos.** El total de eventos no basta. Se mira junto a otras cifras:

| Comparación | Qué indica |
| --- | --- |
| Eventos por sesión (`session_id` distintos) | Suben los dos: hay más uso. Baja solo el cociente: se pierden eventos |
| Oficinas con eventos | Si una de las dos deja de enviar, sospecha de la captura |
| La semana frente a las cuatro anteriores | Un cambio brusco. Los domingos flojos no confunden, porque cada semana trae uno |
| `records_duplicated` y `records_rejected` | Si suben, el crecimiento puede ser falso |
| Órdenes del inventario frente a sus eventos | La prueba definitiva: una orden sin evento es un evento perdido |

Son consultas de diagnóstico, no parte del reporte. La última lee las tablas del inventario, que el pipeline no usa para calcular; queda como comprobación pendiente.

### Recuperabilidad

**Caída de la base de datos.** Si falla el guardado tras agrupar, `pipeline_runs` conserva `phase = load`. Primero se reintenta solo la carga, con las filas aún en memoria. Si los reintentos se agotan, la siguiente corrida **empieza la semana desde la extracción**. La fase guardada sirve para diagnosticar, no para saltarse etapas: la extracción siempre se repite, para ver los eventos tardíos. Solo se ahorra la transformación, y solo si los eventos son los mismos que hace menos de una hora ([sección 4.2](#42-tasks)).

Si la base de datos tampoco deja anotar el fallo, queda en Prefect, y la fila en `running` se cierra como abandonada en la siguiente corrida.

**Buffer en el frontend.** Tiene sentido, con límites. Hoy la cola vive en memoria: si la conexión falla, el lote se reintenta tres veces en 14 segundos y se descarta. Un corte de 20 minutos pierde eventos.

Guardarlos en `localStorage` lo evitaría, con estos riesgos:

| Riesgo | Quién lo asume |
| --- | --- |
| Duplicados al reenviar | El servidor, con `event_id` |
| Eventos tardíos | El pipeline, que recalcula la semana. Si pasan de 7 días, los descarta y los cuenta |
| Reloj del navegador mal puesto | El pipeline, al comparar `timestamp` con `received_at` |
| Datos guardados en un equipo compartido, o cola sin límite | El cliente, con caducidad, tamaño máximo y borrado al cerrar sesión |

Al registrar una orden hace falta conexión, así que durante el corte tampoco se crean órdenes. Lo que se puede perder es el evento de una orden guardada justo antes. No se cambia en este hito.

**Reintento de transmisión.** El cliente reintenta con el mismo `eventId`, que hace el papel de `Idempotency-Key` para cada evento. No hace falta otra cabecera.

| Respuesta de `POST /telemetry/events` | Qué hace el cliente |
| --- | --- |
| 200 | Nada más: está guardado. Un evento repetido también responde 200 y cuenta en `stored` |
| 408, 429, 5xx o sin respuesta | Reintenta a los 2, 4 y 8 segundos |
| Otro 4xx | Descarta el lote: repetirlo fallaría igual |

En el ejemplo, el segundo envío encuentra el evento ya guardado y recibe un 200.

### Transversal

**Corridas concurrentes.** La primera corrida crea su fila `running` y el índice único impide una segunda.

- **A mano durante la programada:** responde 409 con el `run_id` de la que está en marcha.
- **La programada durante una manual:** espera unos 7 minutos. Si no se libera, falla en Prefect y hay que lanzarla a mano. Lo pendiente no se pierde, porque la marca no avanzó.
- **Si la que tiene el cerrojo muere:** a los 30 minutos, la siguiente corrida la cierra y continúa.

El cerrojo es de todo el pipeline, no de una semana, porque una corrida puede recalcular varias. Con una duración de minutos, esperar cuesta poco ([sección 3.2](#32-reintentos-y-corridas-a-la-vez)).
