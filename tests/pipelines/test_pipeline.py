"""Pruebas de las tasks que calculan los KPIs del Reporte Semanal de Desempeño.

No usan la base de datos ni arrancan Prefect: `task.fn` es la función de la task, sin
reintentos, caché ni registro. Los eventos se crean en memoria con la forma que tienen en
`telemetry_events`, y las cifras esperadas están calculadas a mano.

Desde la raíz del repositorio:

    uv run --project data/pipelines python -m pytest tests/pipelines/test_pipeline.py
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import count
from uuid import UUID

import pytest
from prefect.states import Failed
from sqlalchemy.exc import OperationalError

import pipeline
from business_performance.extract import COST_VARIANCE, INBOUND, OUTBOUND, SHORTAGE, Event

OCCURRED_AT = datetime(2026, 7, 14, 9, 30, tzinfo=UTC)  # Martes de la semana del 13/07/2026.
VALENCIA_SALES = ("valencia", "b2b-sales")
VALENCIA_LEADERSHIP = ("valencia", "leadership")
MIAMI_SALES = ("miami", "b2b-sales")

_sequence = count(1)


def make_event(
    event_type, office="valencia", programme_id="b2b-sales", *, delay=timedelta(seconds=2), **tags
):
    """Un evento válido, con su propia orden. `tags` cambia o añade propiedades."""
    number = next(_sequence)
    valid_tags = {
        "order_id": number,
        "office": office,
        "product_id": 7,
        "product_category": "kit",
        "programme_id": programme_id,
        "quantity": 1,
        "currency": "USD" if office == "miami" else "EUR",
    }
    if event_type in (INBOUND, COST_VARIANCE):
        valid_tags["unit_cost"] = 10.0
    return Event(
        event_id=UUID(int=number),
        event_type=event_type,
        timestamp=OCCURRED_AT,
        received_at=OCCURRED_AT + delay,
        tags=valid_tags | tags,
    )


# --- KPI: Costo de material por oficina/programa ---


def test_total_material_cost_adds_quantity_by_unit_cost_of_inbound_orders():
    orders = [
        make_event(INBOUND, quantity=50, unit_cost=20.10),  # 1005,00
        make_event(INBOUND, quantity=30, unit_cost=7.85),  # 235,50
        # No son entradas de material: no cuestan nada, aunque una lleve `unit_cost`.
        make_event(OUTBOUND, quantity=99),
        make_event(COST_VARIANCE, quantity=30, unit_cost=7.85),
    ]

    # Decimal exacto, porque es dinero: la coma flotante arrastra errores de redondeo.
    assert pipeline.calculate_total_material_cost.fn(orders) == {VALENCIA_SALES: Decimal("1240.50")}


def test_total_material_cost_never_mixes_offices_or_programmes():
    orders = [
        make_event(INBOUND, "valencia", "b2b-sales", quantity=2, unit_cost=100),
        make_event(INBOUND, "miami", "b2b-sales", quantity=3, unit_cost=100),
        make_event(INBOUND, "valencia", "leadership", quantity=4, unit_cost=100),
    ]

    # Valencia va en EUR y Miami en USD: sumarlos daría una cifra sin sentido.
    assert pipeline.calculate_total_material_cost.fn(orders) == {
        VALENCIA_SALES: 200,
        MIAMI_SALES: 300,
        VALENCIA_LEADERSHIP: 400,
    }


# --- KPI: Kits entregados ---


def test_kits_delivered_counts_outbound_orders_and_not_units():
    orders = [
        make_event(OUTBOUND, quantity=12),
        make_event(OUTBOUND, quantity=5),
        make_event(OUTBOUND, "miami", quantity=1),
        make_event(INBOUND, quantity=40),
    ]

    assert pipeline.count_kits_delivered.fn(orders) == {VALENCIA_SALES: 2, MIAMI_SALES: 1}


# --- KPI: Frecuencia de escasez ---


def test_shortage_events_counts_only_stock_threshold_triggered():
    orders = [
        make_event(SHORTAGE),
        make_event(SHORTAGE, "miami"),
        make_event(SHORTAGE, "miami"),
        make_event(COST_VARIANCE),
    ]

    assert pipeline.count_shortage_events.fn(orders) == {VALENCIA_SALES: 1, MIAMI_SALES: 2}


# --- KPI: Frecuencia de variación de costo ---


def test_cost_variance_events_counts_only_kit_cost_variance_detected():
    orders = [
        make_event(COST_VARIANCE),
        make_event(COST_VARIANCE),
        make_event(COST_VARIANCE, programme_id="leadership"),
        make_event(SHORTAGE),
    ]

    assert pipeline.count_cost_variance_events.fn(orders) == {
        VALENCIA_SALES: 2,
        VALENCIA_LEADERSHIP: 1,
    }


# --- La fila del reporte ---


def test_office_programme_rows_match_the_briefing_example():
    """La fila de ejemplo del BRIEFING: 1240.50 EUR, 18 kits, 1 escasez y 0 variaciones."""
    events = [
        make_event(INBOUND, quantity=50, unit_cost=20.10),
        make_event(INBOUND, quantity=30, unit_cost=7.85),
        *(make_event(OUTBOUND) for _ in range(18)),
        make_event(SHORTAGE),
        make_event(SHORTAGE, "miami"),
    ]
    orders = pipeline.validate_inventory_orders.fn(events).orders

    miami, valencia = pipeline.build_office_programme_rows.fn(
        material_cost=pipeline.calculate_total_material_cost.fn(orders),
        kits_delivered=pipeline.count_kits_delivered.fn(orders),
        shortages=pipeline.count_shortage_events.fn(orders),
        cost_variances=pipeline.count_cost_variance_events.fn(orders),
    )

    assert (valencia.office, valencia.programme_id, valencia.currency) == (*VALENCIA_SALES, "EUR")
    assert valencia.total_material_cost == Decimal("1240.50")
    assert valencia.kits_delivered_count == 18
    assert valencia.shortage_events_count == 1
    assert valencia.cost_variance_events_count == 0

    # Miami solo tuvo una escasez: tiene fila, en dólares, y lo demás vale 0.
    assert (miami.office, miami.currency, miami.shortage_events_count) == ("miami", "USD", 1)
    assert (miami.total_material_cost, miami.kits_delivered_count) == (0, 0)


# --- Datos inválidos: `POST /telemetry/events` es pública y puede llegar cualquier cosa ---


@pytest.mark.parametrize(
    ("invalid_tags", "reason"),
    [
        ({"office": None}, "invalid_office"),
        ({"office": "madrid"}, "invalid_office"),
        ({"office": {"$ref": "00000000-0000-0000-0000-000000000000"}}, "invalid_office"),
        ({"currency": "USD"}, "currency_mismatch"),
        ({"programme_id": None}, "missing_programme_id"),
        ({"programme_id": "  "}, "missing_programme_id"),
        ({"order_id": None}, "invalid_order_id"),
        ({"quantity": None}, "invalid_quantity"),
        ({"quantity": "12"}, "invalid_quantity"),
        ({"quantity": True}, "invalid_quantity"),
        ({"quantity": -3}, "invalid_quantity"),
        ({"unit_cost": None}, "invalid_unit_cost"),
        ({"unit_cost": "20.10"}, "invalid_unit_cost"),
        ({"unit_cost": float("nan")}, "invalid_unit_cost"),
    ],
)
def test_validate_inventory_orders_rejects_invalid_values_without_failing(invalid_tags, reason):
    valid = make_event(INBOUND)

    validated = pipeline.validate_inventory_orders.fn([make_event(INBOUND, **invalid_tags), valid])

    # El evento malo se descarta y se cuenta. El bueno sigue adelante.
    assert validated.orders == [valid]
    assert validated.records_extracted == 2
    assert validated.rejected_reasons == {reason: 1}


def test_validate_inventory_orders_rejects_events_without_properties():
    empty = Event(UUID(int=0), INBOUND, OCCURRED_AT, OCCURRED_AT, tags={})

    validated = pipeline.validate_inventory_orders.fn([empty])

    assert validated.orders == []
    assert validated.rejected_reasons == {"invalid_office": 1}


@pytest.mark.parametrize("delay", [timedelta(minutes=-6), timedelta(days=8)])
def test_validate_inventory_orders_rejects_a_wrong_clock(delay):
    validated = pipeline.validate_inventory_orders.fn([make_event(OUTBOUND, delay=delay)])

    assert validated.rejected_reasons == {"timestamp_out_of_range": 1}


def test_validate_inventory_orders_keeps_the_first_of_a_repeated_order():
    late = make_event(INBOUND, order_id=900, quantity=99, delay=timedelta(hours=1))
    first = make_event(INBOUND, order_id=900, quantity=2)
    # Mismo número de orden, pero de salida: es otra orden.
    outbound = make_event(OUTBOUND, order_id=900)

    validated = pipeline.validate_inventory_orders.fn([late, first, outbound])

    assert validated.records_duplicated == 1
    assert late not in validated.orders
    assert first in validated.orders and outbound in validated.orders


def test_a_week_without_events_has_no_rows():
    validated = pipeline.validate_inventory_orders.fn([])

    assert (validated.orders, validated.records_extracted) == ([], 0)
    assert pipeline.build_office_programme_rows.fn({}, {}, {}, {}) == []


@pytest.mark.parametrize(("arguments", "retried"), [([], True), (["--no-retries"], False)])
def test_no_retries_leaves_a_lost_connection_to_the_caller(monkeypatch, arguments, retried):
    lost = OperationalError("select 1", {}, OSError("cortada"), connection_invalidated=True)
    monkeypatch.setattr(
        pipeline, "retries_enabled", not pipeline.parse_arguments(arguments).no_retries
    )
    assert pipeline.failed_by_connection(None, None, Failed(data=lost)) is retried


def test_no_retries_does_not_go_with_serve():
    with pytest.raises(SystemExit):
        pipeline.parse_arguments(["--serve", "--no-retries"])
