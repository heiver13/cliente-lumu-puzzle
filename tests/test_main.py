import asyncio
from collections import Counter
from dataclasses import replace

import httpx
from test_workers import SimServer

from puzzle_client.__main__ import Summary, format_summary, parse_args, run
from puzzle_client.config import Settings
from puzzle_client.scheduler import Scheduler

SETTINGS = Settings(
    "http://puzzle.test",
    concurrency=8,
    retries=3,
    open_count=3,
    duration=0.2,
    closing_timeout=5,
    endgame=0,
    tail=0.05,
)


class SlowServer(SimServer):
    """Como SimServer, pero cada respuesta tarda 1 ms: así la ventana se acaba antes que los
    rompecabezas."""

    def __init__(self) -> None:
        super().__init__(puzzles=10_000, pieces=10)
        self.requests = 0

    async def _latency(self) -> None:
        self.requests += 1
        await super()._latency()
        await asyncio.sleep(0.001)


async def test_cuenta_solo_lo_anterior_al_corte_y_cierra_todo_lo_abierto():
    server = SlowServer()
    summary = await run(server, SETTINGS)
    assert 0.2 <= summary.window < 0.3
    assert summary.solved > 0
    assert summary.solved + summary.closed == len(server.solved)
    # El cierre solo termina las k que quedaron abiertas: no abre sesiones nuevas.
    assert summary.closed <= SETTINGS.open_count
    assert server.open == {}
    assert 0 <= summary.tail_solved <= summary.solved
    tiempos = [t for ts in summary.time_to_solve.values() for t in ts]
    assert len(tiempos) == summary.solved
    assert all(0 < t <= summary.window for t in tiempos)


def test_las_opciones_pisan_la_configuracion():
    settings = parse_args(
        ["--k", "4", "--c", "16", "--duration", "10", "--url", "http://x", "--endgame", "0.05"],
        SETTINGS,
    )
    assert settings == Settings("http://x", 16, 3, 4, 10.0, 5, 0.05, 0.05)


def test_sin_opciones_queda_la_configuracion():
    assert parse_args([], SETTINGS) == SETTINGS


def test_resumen():
    summary = Summary(30.0, Counter(UNI=4, LGN=1), 212.4, 3, 4.12, tail=4, tail_solved=2)
    assert format_summary(summary) == (
        "Resueltos en 30.0 s: 5 (LGN 1, UNI 4) · en los últimos 4 s: 2\n"
        "Peticiones/s: 212\n"
        "Cierre: 3 a medias terminados en 4.1 s (no cuentan)"
    )


async def test_un_error_en_la_ventana_cuenta_lo_resuelto_y_cierra_igual():
    server = SlowServer()
    get = server.get
    fallos = [httpx.ConnectError("caído")]

    async def falla_una_vez(session_id, n):
        if server.requests >= 150 and fallos:
            raise fallos.pop()
        return await get(session_id, n)

    server.get = falla_una_vez
    summary = await run(server, SETTINGS)
    assert summary.error == "ConnectError: caído"
    assert summary.window < 0.2
    assert summary.solved + summary.closed == len(server.solved)
    assert summary.left_open == 0
    assert server.open == {}


async def test_el_cierre_tiene_tope_de_tiempo():
    # Siempre sale el id 1: nunca hay una colección sin huecos y ninguna mesa termina.
    server = SlowServer()

    async def sin_id_0(session_id, n):
        await server._latency()
        return 1, "w1"

    server.get = sin_id_0
    async with asyncio.timeout(2):  # sin tope, el cierre no terminaría nunca
        summary = await run(server, replace(SETTINGS, closing_timeout=0.1))
    assert summary.solved == 0
    assert 0.1 <= summary.closing < 0.2
    assert summary.left_open == SETTINGS.open_count
    assert summary.error is None


def test_resumen_con_error_y_sesiones_abiertas():
    summary = Summary(12.5, Counter(NOR=2), 200.0, 0, 60.0, left_open=3, error="ConnectError: x")
    assert format_summary(summary).splitlines()[3:] == [
        "Quedaron 3 sesiones abiertas: reinicia el servicio antes de la siguiente corrida"
        " (fase 1 §4)",
        "Error: ConnectError: x",
    ]


def test_resumen_con_tiempos_hasta_ok_true():
    tiempos = {"UNI": [2.0, 3.0, 7.0], "LGN": [9.5]}
    summary = Summary(30.0, Counter(UNI=3, LGN=1), 200.0, 8, 40.0, time_to_solve=tiempos)
    assert format_summary(summary).splitlines()[3] == (
        "Hasta ok:true: LGN mín 9.5 s, mediana 9.5 s · UNI mín 2.0 s, mediana 3.0 s"
    )


async def test_con_final_concentrado_cuenta_igual_y_cierra_todo(monkeypatch):
    llamadas = []
    original = Scheduler.start_endgame
    monkeypatch.setattr(
        Scheduler, "start_endgame", lambda self: llamadas.append(1) or original(self)
    )
    server = SlowServer()
    summary = await run(server, replace(SETTINGS, endgame=0.05))
    assert llamadas == [1]
    assert summary.solved > 0
    assert summary.solved + summary.closed == len(server.solved)
    assert summary.closed <= SETTINGS.open_count
    assert server.open == {}


async def test_con_el_tramo_igual_a_la_ventana_cuenta_todos_los_resueltos():
    server = SlowServer()
    summary = await run(server, replace(SETTINGS, tail=SETTINGS.duration))
    assert summary.tail_solved == summary.solved > 0
