"""Métricas técnicas del sistema, calculadas a partir de `telemetry_events`.

Una función por métrica. Todas siguen los mismos pasos, en este orden:

    cargar (SQL) → refinar (Pandas) → convertir tipos → agrupar → agregar → servir

Todas reciben una conexión y el período `[start_date, end_date)`, con fechas en
UTC. Solo leen, y no tienen un período por defecto: lo decide quien las llama.
Devuelven una lista de diccionarios lista para convertir en JSON.

Los días son días UTC.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import JSON, Connection, DateTime, String, column, select, table

# Solo las columnas que usan las métricas. `user_id` y `session_id` no se leen.
_EVENTS = table(
    "telemetry_events",
    column("event_type", String),
    column("timestamp", DateTime(timezone=True)),
    column("tags", JSON),
)

# Fallos técnicos que el backoffice captura hoy. `api_error_recorded` está en el
# plan, pero nadie lo emite: incluirlo daría un 0 % que parecería «sin errores».
# Una orden rechazada por falta de stock no está: ahí el sistema funciona bien.
ERROR_TYPES = ["api_request_failed", "frontend_error_captured"]

# Cómo puede acabar un intento de entrar. Son los nombres del plan de telemetría:
# el enunciado los llama `user_login_failed` y `user_login_succeeded`.
LOGIN_TYPES = ["login_failed", "login_succeeded"]


def _load(
    connection: Connection,
    start_date: datetime,
    end_date: datetime,
    *,
    columns: list[str],
    event_types: list[str] | None = None,
) -> pd.DataFrame:
    """Cargar: los filtros de fecha y de tipo los aplica la base de datos.

    WHERE timestamp >= :start AND timestamp < :end [AND event_type IN (...)]
    """
    query = select(*map(_EVENTS.c.get, columns)).where(
        _EVENTS.c.timestamp >= start_date, _EVENTS.c.timestamp < end_date
    )
    if event_types is not None:
        query = query.where(_EVENTS.c.event_type.in_(event_types))
    return pd.read_sql(query, connection)


def _add_date(df: pd.DataFrame) -> pd.DataFrame:
    """Convertir tipos: `timestamp` a fecha de verdad y, de ella, el día.

    Siempre antes de agrupar: con textos, `groupby` no falla, agrupa mal.
    """
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df["date"] = df["timestamp"].dt.date
    return df


def _text_tag(df: pd.DataFrame, name: str) -> pd.Series:
    """Una propiedad de `tags` que debe ser texto. Lo que no lo sea queda nulo.

    La ruta que recibe los eventos es pública y no comprueba los valores: sin
    esto, un solo evento con una lista en `route` haría fallar el informe.
    """
    values = df["tags"].str.get(name)
    return values.where(values.map(type) == str)


def _duration_tag(df: pd.DataFrame, name: str) -> pd.Series:
    """Una propiedad de `tags` que debe ser una duración. Lo que no lo sea queda nulo."""
    values = df["tags"].str.get(name)
    values = values.where(values.map(type).isin([int, float]))
    # Pasando por texto, un entero de 400 cifras da infinito en vez de un error.
    numbers = pd.to_numeric(values.astype(str), errors="coerce").astype("float64")
    return numbers.where(numbers.between(0, math.inf, inclusive="left"))


def _serve(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Servir: una lista de diccionarios. JSON no tiene fechas ni `NaN`."""
    df["date"] = df["date"].astype(str)
    df = df.astype(object)
    return df.where(df.notna(), None).to_dict(orient="records")


def events_per_day(
    connection: Connection, start_date: datetime, end_date: datetime
) -> list[dict[str, Any]]:
    """¿Cuánto se usa el sistema cada día y qué eventos dominan?

    MÉTRICA = recuento de eventos, por día y tipo.
    """
    df = _load(connection, start_date, end_date, columns=["timestamp", "event_type"])
    df = _add_date(df)
    result = df.groupby(["date", "event_type"]).agg(events=("timestamp", "count"))
    return _serve(result.reset_index())


def error_rate_by_type(
    connection: Connection, start_date: datetime, end_date: datetime
) -> list[dict[str, Any]]:
    """¿Qué parte de los eventos de cada día son fallos técnicos, y de qué tipo?

    MÉTRICA = fallos / todos los eventos del día, por día y tipo de fallo.

    Se cargan todos los tipos porque el total del día es el divisor. Un día con
    eventos y sin fallos sale con 0: no es lo mismo que un día sin datos.
    """
    df = _load(connection, start_date, end_date, columns=["timestamp", "event_type"])
    df = _add_date(df)
    # Una fila por día y una columna por tipo de evento.
    per_day = df.groupby(["date", "event_type"])["timestamp"].count().unstack(fill_value=0)
    totals = per_day.sum(axis="columns").rename("total_events")
    errors = per_day.reindex(columns=ERROR_TYPES, fill_value=0).rename_axis(columns="event_type")
    # De vuelta a una fila por día y tipo de fallo, con el total del día al lado.
    result = errors.stack().rename("errors").reset_index().merge(totals.reset_index(), on="date")
    result["error_rate"] = (result["errors"] / result["total_events"]).round(4)
    return _serve(result)


def page_load_by_route(
    connection: Connection, start_date: datetime, end_date: datetime
) -> list[dict[str, Any]]:
    """¿Qué pantallas tardan más en cargar, y es culpa del servidor o del navegador?

    MÉTRICA = media y percentil 95 de la carga, por día y pantalla.

    `lcp_ms` es cuándo se ve el contenido principal y `ttfb_ms`, cuándo empieza a
    responder el servidor. El percentil 95 enseña las cargas lentas que la media
    esconde. `ttfb_ms` es opcional en el evento: si falta en todas, sale nulo.
    """
    df = _load(
        connection,
        start_date,
        end_date,
        columns=["timestamp", "tags"],
        event_types=["page_load_recorded"],
    )
    df["route"] = _text_tag(df, "route")
    df["lcp_ms"] = _duration_tag(df, "lcp_ms")
    df["ttfb_ms"] = _duration_tag(df, "ttfb_ms")
    df = _add_date(df.dropna(subset=["route", "lcp_ms"]))
    groups = df.groupby(["date", "route"])
    result = groups.agg(
        loads=("lcp_ms", "count"),
        lcp_ms_avg=("lcp_ms", "mean"),
        ttfb_ms_avg=("ttfb_ms", "mean"),
    )
    result["lcp_ms_p95"] = groups["lcp_ms"].quantile(0.95)
    return _serve(result.round(1).reset_index())


def auth_failure_rate(
    connection: Connection, start_date: datetime, end_date: datetime
) -> list[dict[str, Any]]:
    """¿Qué parte de los intentos de entrar falla cada día?

    MÉTRICA = login_failed / (login_failed + login_succeeded), por día.

    Un día sin intentos no sale: no hay nada que dividir.
    """
    df = _load(
        connection,
        start_date,
        end_date,
        columns=["timestamp", "event_type"],
        event_types=LOGIN_TYPES,
    )
    df = _add_date(df)
    per_day = df.groupby(["date", "event_type"])["timestamp"].count().unstack(fill_value=0)
    # Si en todo el período falta uno de los dos tipos, su columna no existe: se añade con 0.
    per_day = per_day.reindex(columns=LOGIN_TYPES, fill_value=0)
    result = pd.DataFrame(
        {"failed": per_day["login_failed"], "attempts": per_day.sum(axis="columns")}
    )
    result["failure_rate"] = (result["failed"] / result["attempts"]).round(4)
    return _serve(result.reset_index())
