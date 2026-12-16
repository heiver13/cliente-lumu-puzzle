import asyncio
import random

import httpx
import pytest

from puzzle_client.api import NoCapacity, SessionClosed
from puzzle_client.scheduler import Scheduler
from puzzle_client.workers import run_workers, serve_once


class SimServer:
    """Servidor en memoria con las reglas de la fase 1.

    Las piezas de una sesión salen al azar, con palabras repetidas (§1). /submit
    solo acepta todas las palabras ordenadas por id (§2) y tras ok:true la sesión
    da 404. Cada respuesta cede el turno unas veces, para que las peticiones se
    solapen. Cuando se acaban los rompecabezas, /start responde 503.
    """

    def __init__(self, puzzles: int, pieces: int, seed: int = 0) -> None:
        self._rng = random.Random(seed)
        self._left = puzzles
        self._pieces = pieces
        self.open: dict[str, list[str]] = {}
        self.solved: list[str] = []
        self.submits = 0
        self.in_flight = 0
        self.max_in_flight = 0

    async def _latency(self) -> None:
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        for _ in range(self._rng.randrange(4)):
            await asyncio.sleep(0)
        self.in_flight -= 1

    async def start(self) -> tuple[str, str]:
        await self._latency()
        if not self._left:
            raise NoCapacity
        self._left -= 1
        session_id = f"s{self._left}"
        self.open[session_id] = [f"w{i % 3}" for i in range(self._pieces)]
        return session_id, "UNI"

    async def get(self, session_id: str, n: int) -> tuple[int, str]:
        await self._latency()
        if session_id not in self.open:
            raise SessionClosed
        piece_id = random.Random(f"{session_id}-{n}").randrange(self._pieces)
        return piece_id, self.open[session_id][piece_id]

    async def submit(self, session_id: str, words: list[str]) -> bool:
        await self._latency()
        self.submits += 1
        if session_id not in self.open:
            raise SessionClosed
        if words != self.open[session_id]:
            return False
        del self.open[session_id]
        self.solved.append(session_id)
        return True


async def run(server: SimServer, k: int, c: int) -> Scheduler:
    scheduler = Scheduler(server, k)
    await scheduler.fill()
    await run_workers(scheduler, server, c)
    return scheduler


@pytest.mark.parametrize(("k", "c"), [(1, 1), (1, 4), (3, 8), (8, 32)])
async def test_resuelven_todos_y_no_dejan_sesiones_abiertas(k, c):
    server = SimServer(puzzles=12, pieces=10)
    scheduler = await run(server, k, c)
    assert sorted(p.session_id for p in scheduler.solved) == sorted(server.solved)
    assert len(server.solved) == 12
    assert server.open == {}


async def test_nunca_hay_mas_de_c_peticiones_en_curso():
    server = SimServer(puzzles=12, pieces=10)
    await run(server, k=3, c=5)
    assert server.max_in_flight == 5


async def test_tras_un_ok_false_siguen_hasta_el_ok_true():
    # Con 10 piezas al azar es casi seguro que antes de completar aparezca un
    # prefijo sin huecos (por ejemplo, solo el id 0): ese envío da ok:false.
    server = SimServer(puzzles=12, pieces=10)
    await run(server, k=3, c=8)
    assert server.submits > len(server.solved)
    assert server.open == {}


async def test_un_error_que_sobrevive_a_los_reintentos_detiene_a_todos():
    server = SimServer(puzzles=12, pieces=10)

    async def caido(session_id, n):
        raise httpx.ConnectError("caído")

    server.get = caido
    with pytest.raises(ExceptionGroup) as error:
        await run(server, k=3, c=8)
    assert error.group_contains(httpx.ConnectError)


async def test_un_submit_cancelado_por_el_corte_se_reenvia_en_el_cierre():
    server = SimServer(puzzles=1, pieces=1)
    scheduler = Scheduler(server, 1)
    await scheduler.fill()
    submit = server.submit
    en_vuelo = asyncio.Event()

    async def submit_sin_respuesta(session_id, words):
        en_vuelo.set()
        await asyncio.Event().wait()

    server.submit = submit_sin_respuesta
    enviando = asyncio.create_task(serve_once(scheduler, server))
    await en_vuelo.wait()
    enviando.cancel()
    with pytest.raises(asyncio.CancelledError):
        await enviando
    server.submit = submit
    scheduler.stop_opening()
    async with asyncio.timeout(1):  # sin reenvío, el cierre daría vueltas para siempre
        await run_workers(scheduler, server, 1)
    assert server.solved == ["s0"]
