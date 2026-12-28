# `reporting` — reporte de desempeño de negocio

Las rutas del **Reporte Semanal de Desempeño por Oficina y Programa**: leerlo, ver cómo fue la última corrida y lanzar otra. Es para Laura (CEO) y Elena (Gerente de L&D).

No es un servicio que se arranque. Es un paquete que instala [`services/api/`](../api/), que monta el router y exige una cuenta de administrador.

## Rutas

| Método y ruta | Qué hace | Respuestas |
| --- | --- | --- |
| `GET /reporting/weekly-office-program-performance` | Los KPIs de una semana, con la forma del [BRIEFING](../../docs/contexts/06b-data-pipelines.es.md). `week_start` es su lunes; sin él, la calculada más reciente | `200` · `404` si no se ha calculado · `422` si no es una fecha o no es lunes |
| `GET /reporting/pipeline-runs/latest` | La última corrida: estado, fase, semanas y recuentos | `200` · `404` si no ha habido ninguna |
| `POST /reporting/pipeline-runs` | Deja una corrida en la [cola](../task_queue/) y vuelve sin esperar. Cuerpo opcional: `{"week_start": "2026-07-13"}` | `202` con el `task_id` · `422` si la semana no se puede calcular · `503` si Redis no responde |

Las tres responden también `401` sin sesión y `403` sin ser administrador.

## Lo que hay que saber

- **`entries` vacía no es un error:** la semana se calculó y no hubo actividad. Si no se ha calculado, la respuesta es `404`.
- **La semana en curso no se puede pedir.** Cierra el lunes a las 00:00 UTC.
- **`202` significa aceptada, no terminada.** Cómo va se ve en `GET /tasks/{task_id}`.
- **Lanzar una corrida necesita Redis y el worker.** Sin Redis, el `POST` da `503` y las dos lecturas funcionan igual. Sin worker da `202`, y la tarea espera en `pending`.
- **Ya no hay `409`.** Dos peticiones seguidas se encolan y se ejecutan por orden. Si coincide con la corrida del lunes, la tarea [se reintenta](../task_queue/README.md#cuando-una-tarea-falla).

## Decisiones

- **Aquí no hay SQL ni cálculos.** Son de [`data/pipelines/business_performance/`](../../data/pipelines/business_performance/), que no importa nada de `services/`. El porqué, en el [diseño](../../data/pipelines/PIPELINE_DESIGN.md#5-integración-con-la-api).
- **El router se construye con `build_router(get_session)`.** Recibe la sesión SQL de la API en vez de importarla, para que la dependencia vaya en un solo sentido.
- **Se importa como `nexova_reporting`.** El nombre se lo da [`pyproject.toml`](./pyproject.toml), igual que en [`telemetry/`](../telemetry/).

| Archivo | Qué es |
| --- | --- |
| [`router.py`](./router.py) | Las tres rutas y la traducción de errores a códigos |
| [`schemas.py`](./schemas.py) | Lo que entra y lo que sale |

## Pruebas

En [`test_reporting_routes.py`](../api/tests/test_reporting_routes.py), con el pipeline simulado. Desde `services/api/`:

```powershell
uv run python -m unittest discover -s tests -p "test_reporting_routes.py"
```
