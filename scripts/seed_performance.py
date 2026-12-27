"""Rellena una copia LOCAL de la API con muchos datos, para medir su rendimiento.

Uso, desde la raíz del repositorio (los pasos completos, en scripts/README.es.md):
    uv run --project services/api python scripts/seed_performance.py --size volume

Dos tamaños: `base`, parecido a lo que hay hoy, y `volume`, el de una empresa
con años de historial. Los datos son inventados pero variados y coherentes:
textos distintos por categoría, fechas repartidas en tres años, importes en la
moneda del país y salidas que nunca superan el stock de ese momento. Con la
misma semilla salen siempre los mismos, así que dos mediciones se comparan.

**No puede tocar los datos reales.** No lee el `.env` ni las variables
`NEXOVA_API_*`: escribe en `services/api/storage/perf/<tamaño>/` (ignorado por
git) y en un Postgres de esta máquina. Con otra máquina en la URL, se niega.
"""

from __future__ import annotations

import argparse
import os
import random
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

REPO_ROOT = Path(__file__).resolve().parent.parent
API_ROOT = REPO_ROOT / "services" / "api"
PERF_ROOT = API_ROOT / "storage" / "perf"
sys.path.insert(0, str(API_ROOT))

from incident_analysis import Branch, IncidentCategory, IncidentOrigin, IncidentStatus  # noqa: E402
from sqlalchemy import insert, select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app.database import build_engine  # noqa: E402
from app.domains.incidents.database import IncidentRepository  # noqa: E402
from app.domains.incidents.schemas import Incident  # noqa: E402
from app.domains.inventory.models import Asset, AssetEntry, AssetExit  # noqa: E402
from app.domains.profiles.database import ProfileRepository  # noqa: E402
from app.domains.profiles.schemas import Profile  # noqa: E402
from app.domains.suppliers.database import SupplierRepository  # noqa: E402
from app.domains.suppliers.schemas import CURRENCY_BY_COUNTRY, Category, Country, SupplierCreate  # noqa: E402
from app.domains.users.database import UserRepository  # noqa: E402
from app.domains.users.schemas import Role, User  # noqa: E402
from app.domains.users.service import hash_password  # noqa: E402

DEFAULT_DATABASE_URL = "postgresql://postgres:perf@127.0.0.1:5433/postgres"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

# Cuenta de la copia local. No existe en ningún otro sitio.
LOGIN_EMAIL = "medicion@nexova.test"
LOGIN_PASSWORD = "medicion-local-2026"

RANDOM_SEED = 2026
# Fecha fija y no «hoy»: los datos no cambian según el día en que se midan.
UNTIL = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)
HISTORY_DAYS = 3 * 365


@dataclass(frozen=True)
class Size:
    incidents: int
    suppliers: int
    users: int
    assets: int
    entries: int
    exits: int


SIZES = {
    "base": Size(incidents=100, suppliers=15, users=3, assets=6, entries=5, exits=3),
    "volume": Size(incidents=5000, suppliers=500, users=120, assets=2000, entries=8000, exits=12000),
}

FIRST_NAMES = (
    "Lucía Marcos Elena Javier Carmen Pablo Nuria Andrés Sofía Daniel Irene Hugo Paula Sergio "
    "Olivia James Emily Michael Grace Kevin Ashley Brian Laura Víctor Alba Rubén"
).split()
LAST_NAMES = (
    "García Martínez Navarro Ferrer Soler Romero Vidal Torres Molina Ortega Iborra Peris "
    "Johnson Miller Davis Rivera Coleman Brooks Hayes Bennett Reyes Foster"
).split()

# (título, descripción) por categoría. `{ref}` y `{team}` se rellenan en cada una.
INCIDENT_TEXTS: dict[IncidentCategory, list[tuple[str, str]]] = {
    IncidentCategory.TECHNICAL_FAILURE: [
        ("El ATS no abre la oferta {ref}", "Al abrir la oferta {ref} la página se queda en blanco. Afecta a {team}."),
        ("Caída de la centralita en {team}", "Las llamadas entrantes se cortan a los pocos segundos. Aviso {ref}."),
        ("El portátil {ref} no arranca", "Se queda en la pantalla de inicio desde la última actualización."),
    ],
    IncidentCategory.PROCESS_ERROR: [
        ("Oferta {ref} publicada con el salario equivocado", "La banda salarial no es la aprobada por {team}."),
        ("Entrevista {ref} citada dos veces", "La persona recibió dos convocatorias con horas distintas."),
    ],
    IncidentCategory.CLIENT_COMPLAINT: [
        ("Cliente descontento con la terna {ref}", "Pide perfiles con más experiencia. Lo lleva {team}."),
        ("Queja por el tiempo de respuesta en {ref}", "El cliente esperaba noticias desde hace una semana."),
    ],
    IncidentCategory.CANDIDATE_ISSUE: [
        ("Candidatura {ref} sin respuesta", "Escribió hace diez días y nadie de {team} le ha contestado."),
        ("Documentación incompleta en {ref}", "Falta el justificante de titulación para cerrar la contratación."),
    ],
    IncidentCategory.STAFF_ISSUE: [
        ("Turno sin cubrir en {team}", "Dos bajas el mismo día dejan el turno de tarde por debajo del mínimo. {ref}."),
        ("Formación pendiente en {team}", "Tres incorporaciones siguen sin el curso inicial. Seguimiento {ref}."),
    ],
    IncidentCategory.SLA_BREACH: [
        ("SLA de primera respuesta superado en {ref}", "Se respondió fuera del plazo del contrato. Equipo: {team}."),
        ("Resolución fuera de plazo del caso {ref}", "El caso se cerró dos días más tarde de lo acordado."),
    ],
    IncidentCategory.DATA_QUALITY: [
        ("Contacto duplicado en el expediente {ref}", "El mismo contacto aparece con dos teléfonos distintos."),
        ("Informe {ref} con totales que no cuadran", "La suma por oficina no coincide con el total de {team}."),
    ],
    IncidentCategory.OTHER: [
        ("Consulta sobre la factura {ref}", "Preguntan a qué servicio corresponde la segunda línea."),
        ("Solicitud de acceso para {team}", "Piden permisos de lectura en la carpeta compartida. {ref}."),
    ],
}
TEAMS = ("Selección IT", "Soporte Valencia", "Soporte Miami", "Formación", "Headhunting", "Operaciones", "Ventas")

SUPPLIER_STEMS = "Talento Empleo Persona Nexo Vértice Horizon Summit Bridge Atlas Faro Pulso Origen Delta Prisma".split()
SUPPLIER_KINDS = "Digital Partners Solutions Consulting Systems Learning Services Group Labs Studio".split()

ASSET_MODELS: dict[str, tuple[str, list[str]]] = {
    "hardware": ("IT", ['Portátil 14"', 'Portátil 16"', "Sobremesa compacto", 'Monitor 27"', "Tableta de firma"]),
    "peripherals": ("PER", ["Ratón ergonómico", "Teclado inalámbrico", "Hub USB-C", "Auriculares con micrófono"]),
    "office_supplies": ("OFF", ["Resma de papel A4", "Archivador", "Tóner negro", "Pack de bolígrafos"]),
    "training_materials": ("TRN", ["Cuaderno de liderazgo", "Manual de ventas", "Kit de dinámicas de grupo"]),
}
ASSET_VARIANTS = ("Business", "Pro", "Básico", "Reforzado", "Compacto", "Plus")
VENDORS = ("Dell Direct", "Amazon Business", "Lyreco", "Office Depot", "PCComponentes Pro", "Staples")


def database_url() -> str:
    """La URL del Postgres de medición. Cualquier máquina que no sea esta se rechaza."""
    url = os.environ.get("NEXOVA_PERF_DATABASE_URL") or DEFAULT_DATABASE_URL
    if make_url(url).host not in LOCAL_HOSTS:
        raise SystemExit("La base de datos de medición tiene que estar en esta máquina: se borra entera cada vez.")
    return url


def perf_paths(size: str) -> dict[str, Path]:
    folder = PERF_ROOT / size
    return {name: folder / f"{name}.json" for name in ("suppliers", "users", "profiles", "incidents", "password_resets")}


def _full_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)} {rng.choice(LAST_NAMES)}"


def _moment(rng: random.Random) -> datetime:
    return UNTIL - timedelta(seconds=rng.randrange(HISTORY_DAYS * 86400))


def _uuid(rng: random.Random) -> UUID:
    return UUID(int=rng.getrandbits(128), version=4)


def build_incidents(rng: random.Random, count: int) -> list[Incident]:
    incidents = []
    for number in range(1, count + 1):
        category = rng.choices(list(INCIDENT_TEXTS), weights=(30, 14, 16, 12, 8, 9, 7, 4))[0]
        title, description = rng.choice(INCIDENT_TEXTS[category])
        fields = {"ref": f"NX-{number:05d}", "team": rng.choice(TEAMS)}
        created_at = _moment(rng)
        # Lo antiguo está casi todo cerrado; lo del último mes, casi todo abierto.
        recent = UNTIL - created_at < timedelta(days=30)
        status = rng.choices(
            [IncidentStatus.OPEN, IncidentStatus.IN_PROGRESS, IncidentStatus.RESOLVED, IncidentStatus.DISCARDED],
            weights=(45, 35, 15, 5) if recent else (3, 4, 85, 8),
        )[0]
        elapsed = timedelta(0) if status is IncidentStatus.OPEN else timedelta(minutes=rng.randrange(20, 14400))
        incidents.append(
            Incident(
                id=_uuid(rng),
                title=title.format(**fields),
                description=description.format(**fields),
                category=category,
                status=status,
                origin=rng.choices(list(IncidentOrigin), weights=[5, 3, 4])[0],
                branch=rng.choice(list(Branch)),
                created_at=created_at,
                updated_at=min(created_at + elapsed, UNTIL),
            )
        )
    return incidents


def build_suppliers(rng: random.Random, count: int) -> list[dict]:
    names = [f"{stem} {kind}" for stem in SUPPLIER_STEMS for kind in SUPPLIER_KINDS]
    names += [f"{name} {region}" for region in ("Iberia", "Florida", "Levante") for name in names]
    documents = []
    for name in rng.sample(names, count):
        country = rng.choices([Country.SPAIN, Country.USA], weights=(3, 2))[0]
        supplier = SupplierCreate(
            name=name,
            country=country,
            categories=rng.sample(list(Category), rng.choice((1, 1, 2, 3))),
            monthly_rate=round(rng.uniform(40, 4800), 2),
            currency=CURRENCY_BY_COUNTRY[country],
            status=rng.choices(["active", "suspended"], weights=(9, 1))[0],
            contract_renewal_date=date(2027, 1, 1) + timedelta(days=rng.randrange(700)),
            contact_email=f"cuentas@{name.lower().replace(' ', '-').replace('é', 'e')}.example",
            notes=f"Contrato gestionado por {rng.choice(TEAMS)}. Contacto: {_full_name(rng)}.",
        )
        documents.append(supplier.model_dump(mode="json") | {"updated_at": _moment(rng).isoformat()})
    return documents


def build_users(rng: random.Random, count: int) -> list[User]:
    # Un solo hash para todas: bcrypt es lento a propósito y nadie entra con las demás.
    hashed = hash_password(LOGIN_PASSWORD)
    users = []
    for number in range(count):
        # La cuenta de la medición, en medio del fichero.
        is_login = number == count // 2
        users.append(
            User(
                id=_uuid(rng),
                email=LOGIN_EMAIL if is_login else f"persona{number:03d}@nexova.test",
                role=Role.ADMIN if is_login else rng.choices([Role.USER, Role.MANAGER], weights=(9, 1))[0],
                is_active=is_login or rng.random() > 0.05,
                created_at=_moment(rng),
                hashed_password=hashed,
            )
        )
    return users


def build_inventory(rng: random.Random, size: Size, user_ids: list[str]) -> tuple[list[dict], list[dict], list[dict]]:
    """Activos, entradas y salidas. Las órdenes van por SKU: el `id` lo pone Postgres."""
    assets = []
    for number in range(1, size.assets + 1):
        category = rng.choice(list(ASSET_MODELS))
        prefix, models = ASSET_MODELS[category]
        assets.append(
            {
                "name": f"{rng.choice(models)} {rng.choice(ASSET_VARIANTS)}",
                "sku": f"NXV-{prefix}-{number:04d}",
                "category": category,
                "office": rng.choice(("Valencia", "Miami")),
            }
        )

    # Movimientos en orden de fecha: así cada salida se comprueba contra el
    # stock que había en ese momento, no contra el final.
    kinds = ["entry"] * size.entries + ["exit"] * size.exits
    rng.shuffle(kinds)
    moments = sorted(_moment(rng) for _ in kinds)
    stock = {asset["sku"]: 0 for asset in assets}
    by_sku = {asset["sku"]: asset for asset in assets}
    available: list[str] = []
    entries, exits = [], []
    pending_exits = 0
    for kind, created_at in zip(kinds, moments, strict=True):
        if kind == "exit" and not available:
            pending_exits += 1  # Aún no ha entrado nada: esa salida se hace al final.
            continue
        if kind == "entry":
            sku = rng.choice(assets)["sku"]
            quantity = rng.randrange(5, 60)
            if stock[sku] == 0:
                available.append(sku)
            stock[sku] += quantity
            entries.append(_order(rng, by_sku[sku], quantity, created_at, user_ids) | {"supplier": rng.choice(VENDORS)})
        else:
            exits.append(_exit(rng, by_sku, stock, available, created_at, user_ids))
    for _ in range(pending_exits):
        exits.append(_exit(rng, by_sku, stock, available, UNTIL, user_ids))
    return assets, entries, exits


def _order(rng: random.Random, asset: dict, quantity: int, created_at: datetime, user_ids: list[str]) -> dict:
    return {
        "sku": asset["sku"],
        "quantity": quantity,
        "office": asset["office"],
        "created_at": created_at,
        "user_uuid": rng.choice(user_ids),
    }


def _exit(rng, by_sku, stock, available, created_at, user_ids) -> dict:
    index = rng.randrange(len(available))
    sku = available[index]
    is_allocation = by_sku[sku]["category"] in ("hardware", "peripherals")
    quantity = 1 if is_allocation else rng.randrange(1, min(stock[sku], 8) + 1)
    stock[sku] -= quantity
    if stock[sku] == 0:
        available.pop(index)
    return _order(rng, by_sku[sku], quantity, created_at, user_ids) | {
        "exit_type": "allocation" if is_allocation else "consumption",
        "assigned_to": _full_name(rng) if is_allocation else None,
    }


def write_inventory(assets: list[dict], entries: list[dict], exits: list[dict]) -> None:
    engine = build_engine(database_url())
    try:
        SQLModel.metadata.drop_all(engine)
        SQLModel.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(insert(Asset), assets)
            ids = dict(connection.execute(select(Asset.sku, Asset.id)).all())
            for model, orders in ((AssetEntry, entries), (AssetExit, exits)):
                rows = [{k: v for k, v in o.items() if k != "sku"} | {"asset_id": ids[o["sku"]]} for o in orders]
                connection.execute(insert(model), rows)
    finally:
        engine.dispose()


def seed(size_name: str) -> Size:
    size = SIZES[size_name]
    database_url()  # Si la URL no es local, se para antes de borrar nada.
    rng = random.Random(RANDOM_SEED)
    paths = perf_paths(size_name)
    shutil.rmtree(PERF_ROOT / size_name, ignore_errors=True)

    # Todas las filas de golpe (`insert_multiple`): TinyDB reescribe el fichero
    # entero en cada escritura, y 5.000 escrituras tardarían minutos. Se usa la
    # tabla interna del repositorio para que el fichero tenga su mismo formato.
    users = build_users(rng, size.users)
    with UserRepository(paths["users"]) as repo:
        repo._table.insert_multiple(user.model_dump(mode="json") for user in users)
    # Cada cuenta tiene su perfil, como al registrarse. Teléfono y dirección, vacíos.
    with ProfileRepository(paths["profiles"]) as repo:
        repo._table.insert_multiple(
            Profile(id=_uuid(rng), user_id=user.id, name=_full_name(rng)).model_dump(mode="json") for user in users
        )
    with IncidentRepository(paths["incidents"]) as repo:
        repo._table.insert_multiple(i.model_dump(mode="json") for i in build_incidents(rng, size.incidents))
    with SupplierRepository(paths["suppliers"]) as repo:
        repo._table.insert_multiple(build_suppliers(rng, size.suppliers))
    write_inventory(*build_inventory(rng, size, [str(user.id) for user in users]))
    return size


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Datos de volumen para medir la API en local")
    parser.add_argument("--size", choices=SIZES, default="volume")
    size = seed(parser.parse_args().size)
    print(f"Datos listos: {size}")


if __name__ == "__main__":
    main()
