# `telemetry` — análisis de la telemetría

Calcula métricas **técnicas** a partir de los eventos guardados en `telemetry_events` (Supabase): cuánto se usa el sistema, qué falla y qué va lento. Lo pide el proyecto «Telemetría de tu compañía – Reporte técnico». Las métricas de negocio no van aquí: llegan con los pipelines de datos.

No es un servicio que se arranque. Es un paquete que instala [`services/api/`](../api/), donde `GET /telemetry/report` sirve todas las métricas ([cómo se usa](../api/README.md#leer-el-informe)). El backoffice las enseña en [`/telemetry`](../../uis/backoffice/README.md#telemetría-telemetry).

## Métricas

Todas están en [`analysis.py`](./analysis.py). El día es siempre el día UTC.

| Función | Pregunta que responde | Agrupada por | Qué devuelve |
| --- | --- | --- | --- |
| `events_per_day` | ¿Cuánto se usa el sistema y qué eventos dominan? | Día y tipo de evento | `events` |
| `error_rate_by_type` | ¿Qué parte de los eventos son fallos técnicos, y de qué tipo? | Día y tipo de fallo | `errors`, `total_events`, `error_rate` (de 0 a 1) |
| `page_load_by_route` | ¿Qué pantallas cargan lentas, y es por el servidor o por el navegador? | Día y pantalla | `loads`, `lcp_ms_avg`, `lcp_ms_p95`, `ttfb_ms_avg` |
| `auth_failure_rate` | ¿Qué parte de los intentos de entrar falla? | Día | `failed`, `attempts`, `failure_rate` (de 0 a 1) |

Cada función recibe `(connection, start_date, end_date)`, con el inicio incluido y el fin excluido, y sigue el mismo orden: cargar (SQL) → refinar (Pandas) → convertir tipos → agrupar → agregar → servir.

## Lo que hay que saber al leer los números

- **La latencia es la del navegador, no la de la API.** `api_latency_recorded` está en el [plan](../../docs/telemetry/telemetry-plan.md), pero nadie lo emite todavía.
- **Los errores 500 de la API no se cuentan**, por lo mismo: `api_error_recorded` no se emite. Solo se cuentan los fallos que ve el navegador.
- **Una orden rechazada no es un fallo técnico.** Si no hay stock y el sistema lo impide, funciona bien.
- **Un día con eventos y sin fallos sale con 0.** Un día que no aparece es un día sin eventos.
- **Un login fallido no siempre es una contraseña mala.** `login_failed` también se emite si falla la red o el servidor. El motivo está en `reason`, que esta métrica no separa.
- **Solo se ven los intentos hechos desde el formulario.** Un ataque directo a la API no deja evento. Cuenta también la entrada automática tras registrarse.
- **En `auth_failure_rate`, un día sin intentos no sale**, aunque tenga otros eventos.
- **Con pocas cargas, el percentil 95 es casi el máximo.** Mirar siempre `loads`.

## Decisiones

- **Un paquete y no un dominio de la API**, porque el enunciado fija la ruta `services/telemetry/analysis.py`. Se importa como `nexova_telemetry`: el nombre se lo da [`pyproject.toml`](./pyproject.toml).
- **Los eventos de login conservan los nombres del plan:** `login_failed` y `login_succeeded`. El enunciado los llama `user_login_failed` y `user_login_succeeded`, pero cambiarlos rompería el contrato y los datos ya guardados.
- **Las funciones no tienen un período por defecto.** Lo decide quien las llama, una sola vez, para que todas miren la misma ventana.
- **Los valores raros se descartan.** La ruta que recibe los eventos es pública y solo comprueba los nombres de las propiedades. Un evento manipulado no debe tumbar el informe.

## Pruebas

Están en [`test_telemetry_analysis.py`](../api/tests/test_telemetry_analysis.py), para probar contra el modelo real de la tabla. Las de la ruta, en [`test_telemetry_report.py`](../api/tests/test_telemetry_report.py). Desde `services/api/`:

```powershell
uv sync
uv run python -m unittest discover -s tests -p "test_telemetry_analysis.py"
```
