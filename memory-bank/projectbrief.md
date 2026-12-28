# Contexto de negocio — Nexova Solutions

> Qué empresa es, quién decide, qué problema resolvemos y con qué palabras se nombra cada cosa.
> Fuente de verdad: [`CONTEXT.md`](../CONTEXT.md). Si algo aquí lo contradice, manda `CONTEXT.md`.

## La empresa

Nexova Solutions es una **consultora B2B de recursos humanos y selección de talento**, fundada en 2011.

| Dato | Valor |
| --- | --- |
| Sedes | Valencia (España) — sede central · Miami (Florida) — expansión |
| Plantilla | 120 empleados |
| Facturación | ~8 M$ anuales |
| Líneas de negocio | Headhunting de mandos medios y directivos · Outsourcing de soporte al cliente · Formación corporativa |
| Clientes | Medianas empresas de tecnología, retail y servicios financieros |
| CEO | Laura Mendoza (fundadora) |

Sus clientes **no son consumidores anónimos**: son equipos profesionales con flujos de trabajo y expectativas concretas. Todo lo que construimos se diseña para un usuario que trabaja con la herramienta ocho horas al día, no para un visitante ocasional.

## El problema de fondo

Nexova tiene reputación, red de contactos y experiencia. Lo que no tiene es **infraestructura**. Doce años de herramientas introducidas una a una y nunca conectadas: un ATS hecho a medida en los 2010, HubSpot, un Zendesk legacy, Google Workspace de pegamento y hojas de cálculo haciendo de sistemas de gestión. Sin telemetría, sin logs centralizados, sin una imagen del negocio en tiempo real.

La consecuencia medible: los consultores dedican la mayor parte del tiempo a tareas manuales, los clientes no ven el estado de sus procesos, soporte incumple su SLA y la dirección decide con datos de hace una semana.

Laura ha montado un equipo de AI Engineering para cerrar esa brecha. **Este monorepo es el trabajo de ese equipo.**

## Quién pide qué

| Área | Responsable | Dolor actual | Qué necesita |
| --- | --- | --- | --- |
| **Operaciones de Selección** (negocio principal) | Javier Almeida · 40 consultores | Criba manual de 30-80 CVs por proceso; sin estado en tiempo real; matching por intuición | Scoring y ranking de CVs, RAG sobre la base de candidatos, portal de candidato, agente de comunicación |
| **Formación Corporativa** | Elena Vargas · 12 personas | Catálogo en PDF trimestral, inscripciones por Google Form, cero personalización | Catálogo con búsqueda e inscripción, recomendador, portal del alumno, chatbot formativo |
| **Soporte al Cliente** (externalizado) | Roberto Díaz · 30 agentes | Sin base de conocimiento; resolución media 48 h frente a un SLA de 24 h | Chatbot de primera línea con RAG (objetivo: 40 % sin humano), KB con búsqueda semántica, dashboard en vivo, análisis de sentimiento |
| **Ventas y Desarrollo de Negocio** | 18 personas (6 account managers, 12 SDRs) | CRM usado por el 40 % del equipo; prospección manual; deals perdidos por falta de seguimiento | Dashboard de pipeline, secuencias automatizadas, alertas de inactividad, agente que sugiera el ángulo de propuesta |
| **Marketing y Comunicación** | Carmen Ruiz | Web de 2019 lenta y no accesible; sin medición de conversión | Web nueva con SEO/GEO y schema.org, pipeline de contenido con IA, dashboard de marketing |
| **Recursos Humanos** (interno) | Patricia Solís · 4 personas | Vacaciones y consultas por email y hoja de cálculo; onboarding manual | Portal interno, onboarding automatizado, KPIs de RRHH, agente de políticas |
| **Tecnología** | Sergio Molina (CTO) · 6 personas | Stack desconectado, sin telemetría, despliegues manuales | Telemetría y logging, pipeline de datos, monitorización con alertas, agente de arquitectura |
| **Dirección** | Laura Mendoza (CEO) | Informe semanal en PDF que cuesta 4-8 h por manager y llega caducado | Dashboard ejecutivo unificado, informe automático, alertas por umbral, asistente en lenguaje natural |

**Sergio Molina (CTO) es nuestro interlocutor técnico directo.** Los encargos llegan por correo suyo o con copia a él.

## Qué se está construyendo

Un único sistema que crece hito a hito. Lo entregado hasta hoy y lo que viene está en [`progress.md`](./progress.md); el stack y las decisiones, en [`techContext.md`](./techContext.md).

El eje del proyecto es **Operaciones de Selección**, porque es el negocio principal de Nexova y porque la propia herramienta es una demostración de lo que la empresa vende: encontrar a las personas adecuadas.

## Vocabulario de dominio

El código y la interfaz usan estas palabras, y solo estas. Cambiarlas rompe el lenguaje común con el cliente.

| Término | Qué significa aquí |
| --- | --- |
| **Candidatura** | La postulación de una persona a un puesto concreto. No "solicitud" ni "aplicación". |
| **Estado** (`status`) | En qué punto de la decisión está la candidatura: Recibida, En proceso, Seleccionada, Descartada |
| **Etapa** (`stage`) | En qué punto del circuito está: Pendiente de revisión, En revisión, Entrevista personal, Entrevista técnica, Oferta presentada |
| **Proceso de selección** | El encargo completo de cubrir una vacante para un cliente, de principio a fin |
| **Consultor** | La persona de Nexova que lleva un proceso de selección |
| **Nota interna** | Anotación del consultor tras una llamada o entrevista. **Nunca visible para el candidato.** |
| **Scoring** | Puntuación de un candidato frente a una vacante. Debe ser **explicable**: si no se puede justificar, no sirve. |
| **SLA** | Compromiso de tiempo de respuesta con el cliente. En soporte son 24 h. |

### Vocabulario de inventario — a partir del hito 5

Lo fija el ticket **NXV-0201** ([`docs/contexts/05-backend-development.es.md`](../docs/contexts/05-backend-development.es.md)). Se usa literalmente:

| Término | Qué significa aquí | Nombre en el código |
| --- | --- | --- |
| **Activo** | Equipo o material de la empresa: portátiles, periféricos, material de oficina, materiales de formación | `Asset` |
| **Entrada de activos** | Una compra o entrega de proveedor recibida por Nexova | `AssetEntry` |
| **Salida de activos** | Una asignación a un empleado (`allocation`) o un consumo (`consumption`) | `AssetExit` |
| **Stock** | Resultado neto de entradas menos salidas. **Se calcula, nunca se almacena ni se establece a mano** | `current_stock` |
| **Oficina** | `"Valencia"` o `"Miami"`. Ambas conviven en las mismas tablas y se filtran por este campo | `office` |

**Cada activo es de una oficina, y sus órdenes también.** El ticket da `office` al activo y a cada orden, pero no dice qué pasa si no coinciden. Diego lo decidió el 14/12/2026 (opción A): una orden en una oficina distinta a la de su activo se rechaza con `400`. El portátil de Valencia (`NXV-IT-001`) y el de Miami (`NXV-IT-002`) son dos activos, cada uno con su stock.

**Etiquetas en el backoffice** (aprobadas por Diego el 14/12/2026; el ticket solo da los valores en inglés). Viven en [`uis/backoffice/lib/labels.ts`](../uis/backoffice/lib/labels.ts):

| Valor | Etiqueta |
| --- | --- |
| `hardware` · `peripherals` · `office_supplies` · `training_materials` | Hardware · Periféricos · Material de oficina · Material de formación |
| `allocation` · `consumption` | Asignación a un empleado · Consumo |
| Nivel de stock: 0 · 1 a 5 · 6 o más | Sin stock (rojo) · Stock bajo (ámbar) · Disponible (verde) |

### Vocabulario de telemetría — inventario visto desde los eventos

Lo fija el briefing [`06a-telemetry.es.md`](../docs/contexts/06a-telemetry.es.md). Nombra las mismas cosas que el ticket NXV-0201 con otras palabras. **Estos nombres se usan solo en los eventos**; el código sigue con los suyos:

| En los eventos | En el código | Diferencia |
| --- | --- | --- |
| `Product` · `product_id` | `Asset` · `Asset.id` | Ninguna |
| `InboundOrder` · `OutboundOrder` | `AssetEntry` · `AssetExit` | Ninguna |
| `office`: `valencia`, `miami` | `"Valencia"`, `"Miami"` | Minúsculas |
| `currency`: `EUR`, `USD` | No se guarda | Se deduce de la oficina. Nunca se convierte |
| `product_category`: `training_kit`, `certification`, `onboarding_equipment` | `Asset.product_category` | **No equivale a `category`**: `training_materials` puede ser un kit o un certificado |
| `programme_id` | `Asset.programme_id` | Programa o área al que pertenece el material. Los equipos, `onboarding` (decisión de Diego, 24/12/2026) |

### Vocabulario del reporte semanal de negocio

Lo fija el briefing [`06b-data-pipelines.es.md`](../docs/contexts/06b-data-pipelines.es.md). El **Reporte Semanal de Desempeño por Oficina y Programa** es para Laura (CEO) y Elena (Gerente de L&D), listo cada lunes por la mañana. Una fila por `office`, `programme_id` y `week_start`:

| Campo | Qué es |
| --- | --- |
| `total_material_cost` | Suma de `quantity × unit_cost` de las entradas, en la moneda de la oficina |
| `kits_delivered_count` | Número de órdenes de salida, **no de unidades** (decisión de Diego, 27/12/2026) |
| `shortage_events_count` | Veces que el stock cayó por debajo del mínimo |
| `cost_variance_events_count` | Variaciones de costo, **subidas y bajadas** (decisión de Diego, 27/12/2026) |

### Vocabulario de tickets de soporte — analizador de incidencias

Lo fija el briefing [`incidents-file-analysis.es.md`](../docs/contexts/proyectos/incidents-file-analysis.es.md). Interlocutor: **Roberto Díaz** (Customer Support Lead). Los valores se usan literalmente:

| Término | Qué significa aquí | Valores en el código |
| --- | --- | --- |
| **Ticket** | Una incidencia registrada en el helpdesk legado. ID con formato `NXV-XXXXXX` | `ticket_id` |
| **Categoría** | Tipo de incidencia | `TECHNICAL`, `BILLING`, `ACCESS`, `HR_QUERY`, `COMPLAINT` |
| **Estado** | Situación del ticket | `OPEN`, `CLOSED`, `DISCARDED` |
| **Agente** | Agente de soporte que lo atendió (de los 30 del servicio). Formato `AGT-XX` | `agent_id` |
| **Puntuación de satisfacción** | Entero de 1 a 5. **Obligatoria si el ticket está `CLOSED`** | `satisfaction_score` |
| **Registro inválido** | Fila a la que le falta un campo obligatorio o que trae un valor no permitido. Se cuenta y se excluye de las métricas, nunca se ignora en silencio | — |

**`customer_email` es un dato personal**: nunca se imprime, se registra ni se exporta, ni siquiera en un mensaje de error. Por eso el fichero no puede enviarse a herramientas de IA externas.

### Vocabulario del gestor de incidencias centralizado

Lo fija el briefing [`centralized-incident-manager.es.md`](../docs/contexts/proyectos/centralized-incident-manager.es.md). Lo piden **Sergio Molina** (CTO: ver todos los problemas en un sitio y medir tiempos de resolución), **Roberto Díaz** (Customer Support Lead) y **Laura Mendoza** (CEO: cuántas críticas hay abiertas, de qué oficina vienen y cuánto llevan sin resolver). Los valores se usan literalmente; las etiquetas de estado, categoría y origen las aprobó Diego el 19/11/2026, y las de sede son las del briefing:

| Término | Qué significa aquí | Valores en el código → etiqueta |
| --- | --- | --- |
| **Incidencia** | Un problema técnico u operativo registrado en el gestor. No es un ticket del helpdesk legado: el seed convierte los tickets válidos en incidencias | `Incident` |
| **Estado** | Ciclo de vida: `open → in_progress → resolved`, y `discarded` desde `open` o `in_progress`. `resolved` y `discarded` son finales | `open` Abierta · `in_progress` En curso · `resolved` Resuelta · `discarded` Descartada |
| **Categoría** | Tipo de incidencia. La ayuda del formulario lleva la descripción literal del briefing | `technical_failure` Fallo técnico · `process_error` Error de proceso · `client_complaint` Queja de cliente · `candidate_issue` Incidencia con candidato · `staff_issue` Incidencia de personal (RR. HH.) · `sla_breach` Incumplimiento de SLA · `data_quality` Calidad de datos · `other` Otra |
| **Incidencia crítica** | La de categoría `sla_breach`. Se filtra con un clic («Solo incumplimientos de SLA») y va en rojo en la lista y en el resumen | `?category=sla_breach` |
| **Origen** | Quién la reporta | `customer` Cliente corporativo · `branch` Personal de una oficina · `internal` Detección interna |
| **Sede** | De qué oficina viene. `central` cuando no corresponde a una oficina concreta. `remote` es una sede más, y su etiqueta no se confunde con las de Valencia | `central` Central — Sede Valencia · `valencia_operations` Valencia — Operaciones · `miami_office` Miami Office · `remote` Remoto (empleado sin sede fija) |

`branch` es a la vez un **origen** («personal de una oficina») y el nombre del campo **sede**. En la interfaz no se ve: los dos se muestran siempre con su etiqueta.

### Vocabulario de cuentas — autenticación de la API (AUTH-01)

Lo fija el enunciado del ticket **AUTH-01**. Los valores se usan literalmente:

| Término | Qué significa aquí | Nombre en el código |
| --- | --- | --- |
| **Cuenta** | Las credenciales con las que alguien entra: email, contraseña (solo su hash), si está activa y su rol | `User` |
| **Perfil** | Los datos personales de esa cuenta, uno por cuenta: nombre, teléfono y dirección | `Profile` |
| **Rol** | Qué puede hacer la cuenta. Hoy solo `admin` tiene permisos propios: lista cuentas y cambia roles | `admin`, `manager`, `user` |
| **Sesión** | El tiempo que alguien pasa dentro del backoffice con un token válido (30 minutos como mucho). En la interfaz: «Iniciar sesión», «Cerrar sesión», «Tu sesión ha terminado» (AUTH-02) | `lib/session.ts` |
| **Enlace de restablecimiento** | El enlace de un solo uso que llega por email para elegir una contraseña nueva sin saber la actual. Caduca a los 30 minutos y como mucho se envían 3 por cuenta y hora. En la interfaz: «¿Olvidaste tu contraseña?», «Si esa dirección está registrada, recibirás un enlace en breve.» (literal del ticket AUTH-03) | `password_resets` |
| **Cambiar la contraseña** | Con la sesión iniciada y sabiendo la actual, desde Mi perfil. Cierra las demás sesiones de la cuenta (AUTH-03) | `POST /auth/change-password` |

**El perfil y el email son datos personales**, como `customer_email`: las capturas y las pruebas usan cuentas inventadas (`ana@nexova.es`, `prueba@nexova.es`), nunca la de una persona real.

### Etiquetas de dominio — regla dura

Los valores crudos de la API (`in_progress`, `personal_interview`, `offer_presented`…) **no aparecen nunca en la interfaz**. La traducción vive en un único mapa por aplicación. El detalle y la verificación, en [`.agents/rules/backoffice-nextjs.md`](../.agents/rules/backoffice-nextjs.md) y en la skill [`verificar-etiquetas-de-dominio`](../.agents/skills/verificar-etiquetas-de-dominio/SKILL.md).

## Proceso de selección activo

Es el caso real que soportan las herramientas construidas hasta ahora:

| Campo | Valor |
| --- | --- |
| Puesto | Asistente de Dirección |
| Sede | Valencia |
| Perfil | Asistencia ejecutiva, gestión de agenda y viajes, inglés y español profesionales |
| Volumen | Más de 100 candidaturas |
| Origen del encargo | Elena Vargas, por correo a Sergio Molina |

## Restricciones de negocio

- **Idioma de trabajo: español.** Documentación, commits y textos de interfaz en español. El código, los nombres de variables y las carpetas, en inglés.
- **Dos sedes, dos idiomas a futuro.** Miami existe. Ninguna decisión debe cerrar la puerta a una versión en inglés.
- **La IA es el producto, no un adorno.** En Nexova el scoring, el matching, el RAG y los agentes son entregables centrales. No son "mejoras opcionales" que se recortan si falta tiempo.
- **Las notas internas no salen nunca del ámbito interno.** Es información sobre personas.

## Ambigüedades conocidas

Anotadas para que nadie invente una respuesta:

- El briefing del analizador de incidencias dice en su introducción que el fichero de prueba tiene **1,000 filas**, y en "Distribución de datos" que tiene **100**. El fichero entregado tiene 100 y los valores esperados son de 100.
- `CONTEXT.md` nombra a **Megan Clarke** como responsable de Ventas en la descripción de la organización y a **Marcos Ibáñez** en la ficha del departamento. No está resuelto cuál es el vigente. Si un entregable necesita ese nombre, hay que preguntar antes de elegir.
- El briefing 06b no dice quién puede abrir el reporte semanal ni por dónde se avisa si falla. Hay que decidirlo antes de implementarlo.
