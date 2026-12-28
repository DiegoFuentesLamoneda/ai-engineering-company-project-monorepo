"""Punto de entrada del pipeline de desempeño de negocio: flows, subflows y tasks.

Aquí solo está lo que pone Prefect: el orden de las etapas y su estado. Los cálculos
y el SQL son funciones normales de `business_performance/`, que no lo conocen.
Diseño: `PIPELINE_DESIGN.md`.

Desde la raíz del repositorio (opciones, con `--help`):

    uv run --project data/pipelines python data/pipelines/pipeline.py

Frecuencia: cada lunes a las 05:00 UTC, con la semana anterior ya cerrada.
"""

# Sin `from __future__ import annotations`: al lanzarlo el horario, Prefect carga este archivo
# suelto y no sabría resolver los tipos de los parámetros del flow.
import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from prefect import flow, get_run_logger, task
from prefect.client.schemas.objects import FlowRun, State
from prefect.context import FlowRunContext
from prefect.settings import PREFECT_API_URL

from business_performance import runs, transform
from business_performance.database import get_engine, is_connection_error
from business_performance.extract import Event, ExtractedWeek, extract_week
from business_performance.load import load_week
from business_performance.resolve import weeks_to_compute
from business_performance.snapshot import write_snapshot
from business_performance.transform import (
    OfficeProgramme,
    PerformanceRow,
    TransformedWeek,
    ValidatedOrders,
)
from business_performance.weeks import ONE_WEEK, InvalidWeekError, check_requested_week

# Tres reintentos, a los 30 s, 2 min y 5 min. Un corte de Supabase o un reinicio de su
# pooler suele durar segundos o pocos minutos: el primero cubre el parpadeo y los otros
# dan margen a un reinicio. Suman 7,5 minutos, dentro del máximo de la corrida, y tres
# intentos espaciados no cargan una base de datos que ya va mal.
RETRIES = 3
RETRY_DELAY_SECONDS = [30, 120, 300]

RUN_TIMEOUT_SECONDS = 20 * 60

# Lunes a las 05:00 UTC: la semana cierra a las 00:00 y el reporte está listo antes de que
# abra Valencia. Las cinco horas dan margen a los eventos que llegan con retraso.
SCHEDULE_CRON = "0 5 * * 1"
DEPLOYMENT_NAME = "weekly"

# Lo apaga `--no-retries`, cuando los reintentos los hace quien lanza el pipeline.
retries_enabled = True


def failed_by_connection(_task: Any, _task_run: Any, state: State) -> bool:
    """Solo se reintenta un corte de conexión: un dato o un código mal volvería a fallar igual."""
    return retries_enabled and is_connection_error(state.result(raise_on_failure=False))


def current_trigger() -> runs.Trigger:
    """Si esta corrida la lanzó el horario de Prefect o una persona."""
    context = FlowRunContext.get()
    scheduled = context and context.flow_run and context.flow_run.auto_scheduled
    return "schedule" if scheduled else "manual"


def failed_by_connection_or_lock(task_: Any, task_run: Any, state: State) -> bool:
    """La del lunes espera a que acabe la que esté en marcha. A mano, se avisa al momento."""
    busy = isinstance(state.result(raise_on_failure=False), runs.PipelineBusyError)
    if busy:
        return current_trigger() == "schedule"
    return failed_by_connection(task_, task_run, state)


def transform_cache_key(_context: Any, arguments: dict[str, Any]) -> str:
    """La clave de la caché: el contenido de los eventos y el código que los transforma.

    La semana no sirve de clave: con un evento tardío es la misma y el resultado, no.
    Al incluir el código, corregir una regla invalida lo guardado sin tener que acordarse.
    """
    events: list[Event] = arguments["events"]
    content = sorted(
        [str(e.event_id), e.event_type, str(e.timestamp), str(e.received_at), e.tags]
        for e in events
    )
    digest = hashlib.sha256(Path(transform.__file__).read_bytes())
    digest.update(json.dumps(content, sort_keys=True).encode())
    return f"validate_inventory_orders-{digest.hexdigest()}"


@task(
    name="start_run",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection_or_lock,
)
def start_run(run_id: UUID, week_start: date | None) -> runs.Run:
    with get_engine().begin() as connection:
        return runs.start(connection, run_id, current_trigger(), week_start)


@task(
    name="resolve_weeks",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection,
)
def resolve_weeks(week_start: date | None, received_until: datetime) -> list[date]:
    with get_engine().connect() as connection:
        return weeks_to_compute(
            connection, week_start, received_until, runs.last_received_until(connection)
        )


@task(
    name="set_run_phase",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection,
)
def set_run_phase(run_id: UUID, phase: runs.Phase) -> None:
    """Va aparte de cada etapa: si esta falla, su fase tiene que quedar escrita."""
    with get_engine().begin() as connection:
        runs.set_phase(connection, run_id, phase)


@task(
    name="extract_inventory_events",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection,
)
def extract_inventory_events(week_start: date, received_until: datetime) -> ExtractedWeek:
    with get_engine().connect() as connection:
        return extract_week(connection, week_start, received_until)


# Una hora: el plazo del ticket para no repetir una task que ya fue bien. Cubre relanzar
# la corrida tras un fallo en la carga. No puede dar una cifra vieja, porque con otros
# eventos la clave es otra. Las tasks de los KPIs no la llevan: son sumas en memoria, y
# leer el resultado guardado costaría más. Ninguna tiene reintentos: con los mismos datos
# fallaría igual.
@task(
    name="validate_inventory_orders",
    cache_key_fn=transform_cache_key,
    cache_expiration=timedelta(hours=1),
)
def validate_inventory_orders(events: list[Event]) -> ValidatedOrders:
    return transform.validate_orders(events)


@task(name="calculate_total_material_cost")
def calculate_total_material_cost(orders: list[Event]) -> dict[OfficeProgramme, Decimal]:
    """KPI «Costo de material por oficina/programa»."""
    return transform.total_material_cost(orders)


@task(name="count_kits_delivered")
def count_kits_delivered(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """KPI «Kits entregados»."""
    return transform.kits_delivered_count(orders)


@task(name="count_shortage_events")
def count_shortage_events(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """KPI «Frecuencia de escasez»."""
    return transform.shortage_events_count(orders)


@task(name="count_cost_variance_events")
def count_cost_variance_events(orders: list[Event]) -> dict[OfficeProgramme, int]:
    """KPI «Frecuencia de variación de costo»."""
    return transform.cost_variance_events_count(orders)


@task(name="build_office_programme_rows")
def build_office_programme_rows(
    material_cost: dict[OfficeProgramme, Decimal],
    kits_delivered: dict[OfficeProgramme, int],
    shortages: dict[OfficeProgramme, int],
    cost_variances: dict[OfficeProgramme, int],
) -> list[PerformanceRow]:
    return transform.build_rows(material_cost, kits_delivered, shortages, cost_variances)


# Repetirla es seguro: la semana entera va en una transacción con upsert.
@task(
    name="load_weekly_performance",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection,
)
def load_weekly_performance(
    run_id: UUID, week_start: date, week: TransformedWeek, source_events_total: int
) -> int:
    with get_engine().begin() as connection:
        loaded = load_week(connection, week_start, week)
        runs.record_week(connection, run_id, week_start, week, source_events_total, loaded)
    return loaded


@task(name="export_validation_snapshot")
def export_validation_snapshot(
    week_start: date, week: TransformedWeek, source_events_total: int, records_loaded: int
) -> Path:
    return write_snapshot(week_start, week, source_events_total, records_loaded)


@task(
    name="finish_run",
    retries=RETRIES,
    retry_delay_seconds=RETRY_DELAY_SECONDS,
    retry_condition_fn=failed_by_connection,
)
def finish_run(run: runs.Run) -> None:
    with get_engine().begin() as connection:
        runs.complete(connection, run.run_id)


def record_failure(_flow: Any, flow_run: FlowRun, state: State) -> None:
    """Hook de Prefect: anota el fallo en `pipeline_runs`, falle la task que falle."""
    # Sin `run_id` como parámetro, la corrida lleva el id de Prefect (ver el flow).
    run_id = UUID(str(flow_run.parameters.get("run_id") or flow_run.id))
    if state.is_cancelled() or state.is_cancelling():
        message = "cancelled"
    else:
        message = runs.describe_error(state.result(raise_on_failure=False))
    with get_engine().begin() as connection:
        runs.fail(connection, run_id, message)


# Subflows: uno por etapa. Reciben todo por parámetro, así que cada uno se puede lanzar solo.
#
# Los que reciben datos llevan `validate_parameters=False`. Al validar, Prefect busca
# `{"$ref": ...}` dentro de los parámetros y carga el block al que apunta, y las propiedades
# de un evento las escribe cualquiera: `POST /telemetry/events` es pública.


@flow(name="extract_weekly_inventory_events")
def extract_weekly_inventory_events(week_start: date, received_until: datetime) -> ExtractedWeek:
    """Extracción: los eventos de inventario de una semana, tal como están guardados."""
    return extract_inventory_events(week_start, received_until)


@flow(name="calculate_office_programme_kpis", validate_parameters=False)
def calculate_office_programme_kpis(extracted: ExtractedWeek) -> TransformedWeek:
    """Transformación: los cuatro KPIs del BRIEFING. No usa la base de datos."""
    validated = validate_inventory_orders(extracted.events)
    rows = build_office_programme_rows(
        material_cost=calculate_total_material_cost(validated.orders),
        kits_delivered=count_kits_delivered(validated.orders),
        shortages=count_shortage_events(validated.orders),
        cost_variances=count_cost_variance_events(validated.orders),
    )
    return TransformedWeek(
        rows=rows,
        records_extracted=validated.records_extracted,
        records_duplicated=validated.records_duplicated,
        rejected_reasons=validated.rejected_reasons,
    )


@flow(name="load_weekly_office_program_performance", validate_parameters=False)
def load_weekly_office_program_performance(
    run_id: UUID, week_start: date, transformed: TransformedWeek, source_events_total: int
) -> int:
    """Carga: guarda la semana en la tabla de destino y devuelve las filas escritas.

    `run_id` es una corrida en marcha (`start_run`): sin ella no escribe, para que dos
    corridas no carguen a la vez.
    """
    return load_weekly_performance(run_id, week_start, transformed, source_events_total)


@flow(name="export_weekly_validation_snapshot", validate_parameters=False)
def export_weekly_validation_snapshot(
    week_start: date, transformed: TransformedWeek, source_events_total: int, records_loaded: int
) -> Path:
    """Opcional: el reporte ya está guardado cuando se ejecuta."""
    return export_validation_snapshot(week_start, transformed, source_events_total, records_loaded)


@flow(
    name="weekly_office_program_performance",
    timeout_seconds=RUN_TIMEOUT_SECONDS,  # Prefect no lo aplica en Windows.
    on_failure=[record_failure],
    on_cancellation=[record_failure],
    on_crashed=[record_failure],
)
def weekly_office_program_performance(
    week_start: date | None = None, run_id: UUID | None = None
) -> list[date]:
    """Calcula y guarda el reporte semanal. Devuelve las semanas guardadas.

    `run_id` llega cuando la pide otro proceso, que necesita saber cuál es la suya.
    """
    logger = get_run_logger()
    run = start_run(run_id or FlowRunContext.get().flow_run.id, week_start)
    weeks = resolve_weeks(week_start, run.started_at)

    for week in weeks:
        # Entre subflows viaja el estado y no los datos. Prefect lo resuelve al llamar, pero
        # en su base de datos anota solo «<State>»: con los datos, guardaría los costos y
        # fallaría al pasar de 512 KB. `result()` relanza el error original si la etapa falló.
        set_run_phase(run.run_id, "extract")
        extraction = extract_weekly_inventory_events(week, run.started_at, return_state=True)
        source_events_total = extraction.result().source_events_total

        set_run_phase(run.run_id, "transform")
        calculation = calculate_office_programme_kpis(extraction, return_state=True)
        transformed = calculation.result()

        set_run_phase(run.run_id, "load")
        loaded = load_weekly_office_program_performance(
            run.run_id, week, calculation, source_events_total
        )
        logger.info(
            "Semana %s: %d eventos leídos, %d descartados, %d repetidos, %d filas guardadas",
            week,
            transformed.records_extracted,
            transformed.records_rejected,
            transformed.records_duplicated,
            loaded,
        )

        # Paso no crítico. Con `return_state=True`, un fallo llega aquí como un estado
        # y no como una excepción, así que el flow sigue.
        snapshot = export_weekly_validation_snapshot(
            week, calculation, source_events_total, loaded, return_state=True
        )
        if snapshot.is_failed():
            logger.warning(
                "Sin resumen de validación de la semana %s (%s). El reporte sí se ha guardado.",
                week,
                snapshot.message,
            )

    finish_run(run)
    logger.info("Corrida %s completada. Semanas guardadas: %d", run.run_id, len(weeks))
    return weeks


@flow(name="backfill_weekly_performance")
def backfill_weekly_performance(from_week: date, to_week: date) -> None:
    """Recalcula un rango de semanas, cada una con su corrida. Solo a mano."""
    logger = get_run_logger()
    if from_week > to_week:
        raise InvalidWeekError(f"El rango está al revés: {from_week} es posterior a {to_week}.")
    for limit in (from_week, to_week):
        check_requested_week(limit, datetime.now(UTC))

    failed = []
    week = from_week
    while week <= to_week:
        state = weekly_office_program_performance(week, return_state=True)
        if not state.is_completed():
            # Una semana con un problema propio no impide calcular las demás. Sin base de
            # datos, en cambio, fallarían todas, tras 7 minutos de reintentos cada una.
            failed.append(str(week))
            logger.error("Semana %s sin calcular: %s", week, state.message)
            if is_connection_error(state.result(raise_on_failure=False)):
                failed.append("y todas las siguientes, por falta de conexión")
                break
        week += ONE_WEEK
    if failed:
        raise RuntimeError(f"Semanas sin calcular: {', '.join(failed)}.")


def parse_arguments(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Reporte Semanal de Desempeño por Oficina y Programa.",
        epilog="Sin opciones calcula la última semana cerrada y las que tengan eventos tardíos.",
    )
    monday = {"type": date.fromisoformat, "metavar": "AAAA-MM-DD"}
    parser.add_argument("--week", **monday, help="calcula solo la semana que empieza ese lunes")
    parser.add_argument(
        "--run-id", type=UUID, help="id de la corrida; si ya está en marcha, la continúa"
    )
    parser.add_argument(
        "--no-retries",
        action="store_true",
        help="un corte de conexión falla al momento: los reintentos los hace quien lo lanza",
    )
    parser.add_argument("--from-week", **monday, help="recalcula el histórico desde ese lunes")
    parser.add_argument("--to-week", **monday, help="hasta ese lunes, incluido")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="se queda en marcha y lanza la corrida cada lunes a las 05:00 UTC",
    )
    options = parser.parse_args(arguments)

    if (options.from_week is None) != (options.to_week is None):
        parser.error("--from-week y --to-week van juntas")
    if sum([options.week is not None, options.from_week is not None, options.serve]) > 1:
        parser.error("elige solo una: --week, --from-week con --to-week, o --serve")
    if options.run_id and (options.from_week or options.serve):
        parser.error("--run-id es de una sola corrida: no va con --from-week ni con --serve")
    if options.no_retries and options.serve:
        parser.error("--no-retries no va con --serve: nadie más reintentaría la del lunes")
    if options.serve and not PREFECT_API_URL.value():
        # Sin él, Prefect arranca uno temporal que no programa las corridas, y no avisa.
        parser.error("--serve necesita un servidor de Prefect: indica PREFECT_API_URL")
    return options


def main(arguments: list[str] | None = None) -> int:
    """Devuelve el código de salida: 0 si ha ido bien y 1 si ha fallado."""
    global retries_enabled
    options = parse_arguments(arguments)
    retries_enabled = not options.no_retries
    if options.serve:
        # Sin pausar al apagarse: si el proceso está caído un lunes, la corrida queda
        # pendiente en Prefect y sale al volver.
        weekly_office_program_performance.serve(
            name=DEPLOYMENT_NAME, cron=SCHEDULE_CRON, pause_on_shutdown=False
        )
        return 0

    if options.from_week:
        state = backfill_weekly_performance(options.from_week, options.to_week, return_state=True)
    else:
        state = weekly_office_program_performance(
            options.week, options.run_id, return_state=True
        )
    if state.is_completed():
        return 0
    error = state.result(raise_on_failure=False)
    print(f"\nLa corrida ha fallado. {runs.describe_error(error)}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
