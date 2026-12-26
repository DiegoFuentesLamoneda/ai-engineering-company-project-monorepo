"""Caché en memoria con caducidad (TTL) e invalidación. No importa `fastapi`.

Qué se cachea, con qué TTL y por qué: `CACHING_REPORT.md`, en la raíz.

**Aquí no se guardan datos privados.** La clave no lleva al usuario, así que lo
guardado lo recibe cualquiera que pueda llamar a la ruta. Si algún día hace falta
cachear algo de una persona, su `id` tiene que ir en la clave.

No es `functools.lru_cache` porque esa no caduca: un cambio hecho fuera de la API
(el panel de Supabase, un seed) no se vería hasta reiniciar.

Vive en este proceso. Con varios workers, cada uno tendría la suya y una escritura
solo limpiaría la del que la atiende: habría que pasar a Redis.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Hashable, Iterator
from contextlib import contextmanager
from typing import Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    """Un valor por clave, válido `ttl` segundos o hasta que se invalide.

    Al guardar se borran las claves caducadas, así que una clave puede salir de
    la petición (las fechas del informe) sin que la memoria crezca para siempre.
    Dentro del TTL no hay tope: una ruta pública no debe usar claves libres.
    """

    def __init__(self, ttl: float, *, clock: Callable[[], float] = time.monotonic) -> None:
        # monotonic y no la hora del sistema: si el reloj se ajusta, el TTL no.
        self._ttl = ttl
        self._clock = clock
        # Las rutas síncronas corren en un pool de hilos.
        self._lock = threading.Lock()
        self._entries: dict[Hashable, tuple[float, T]] = {}
        self._generation = 0

    def get_or_load(self, key: Hashable, load: Callable[[], T]) -> T:
        """Lo guardado, si sigue vigente. Si no, lo pide a `load` y lo guarda.

        Si `load` falla, el error sale tal cual y no se guarda nada.
        """
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and self._clock() < entry[0]:
                return entry[1]
            generation = self._generation

        # Fuera del cerrojo: una consulta lenta no para a las demás claves.
        value = load()

        with self._lock:
            # Si alguien invalidó mientras se leía, este valor puede ser de antes
            # de la escritura: se devuelve, pero no se guarda.
            if generation == self._generation:
                now = self._clock()
                self._entries = {k: entry for k, entry in self._entries.items() if now < entry[0]}
                self._entries[key] = (now + self._ttl, value)
        return value

    def invalidate(self) -> None:
        """Olvida todas las claves: un cambio en Valencia también afecta a la lista completa."""
        with self._lock:
            self._entries.clear()
            self._generation += 1

    @contextmanager
    def invalidated_after(self) -> Iterator[None]:
        """Invalida al terminar la escritura, **también si falla**.

        Un error no garantiza que no se haya escrito: el `commit` puede ir bien y
        cortarse la conexión después. Invalidar de más solo cuesta una lectura.
        """
        try:
            yield
        finally:
            self.invalidate()
