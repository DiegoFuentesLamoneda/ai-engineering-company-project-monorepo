# `reporting` — reporte de desempeño de negocio

Las rutas del **Reporte Semanal de Desempeño por Oficina y Programa**: leerlo, ver cómo fue la última corrida y lanzar otra. Es para Laura (CEO) y Elena (Gerente de L&D).

No es un servicio que se arranque. Es un paquete que instala [`services/api/`](../api/), que monta el router y exige una cuenta de administrador.

## Rutas

| Método y ruta | Qué hace | Respuestas |
| --- | --- | --- |
| `GET /reporting/weekly-office-program-performance` | Los KPIs de una semana, con la forma del [BRIEFING](../../docs/contexts/06b-data-pipelines.es.md). `week_start` es su lunes; sin él, la calculada más reciente | `200` · `404` si no se ha calculado · `422` si no es una fecha o no es lunes |
| `GET /reporting/pipeline-runs/latest` | La última corrida: estado, fase, semanas y recuentos | `200` · `404` si no ha habido ninguna |
| `POST /reporting/pipeline-runs` | Lanza una corrida y vuelve sin esperar a que acabe. Cuerpo opcional: `{"week_start": "2026-07-13"}` | `202` con el `run_id` · `409` si ya hay otra en marcha · `422` si la semana no se puede calcular · `503` si Prefect no responde |

Las tres responden también `401` sin sesión y `403` sin ser administrador.

## Lo que hay que saber

- **`entries` vacía no es un error:** la semana se calculó y no hubo actividad. Si no se ha calculado, la respuesta es `404`.
- **La semana en curso no se puede pedir.** Cierra el lunes a las 00:00 UTC.
- **`202` significa aceptada, no terminada.** Cómo acaba se ve en `/pipeline-runs/latest`.
- **Lanzar una corrida necesita Prefect en `PREFECT_API_URL`.** En Docker, `docker compose --profile pipeline up`. Sin él, el `POST` da `503` y las dos lecturas funcionan igual.
- **El `503` puede tardar unos 17 s**, porque Prefect reintenta la conexión antes de rendirse.
- **Si Prefect funciona pero el proceso del pipeline está parado, la respuesta es `202`.** La corrida espera en `running` a que el proceso vuelva. Si pasan 30 minutos, la siguiente corrida la cierra como abandonada.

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
