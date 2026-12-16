import asyncio
from collections import Counter

from test_workers import SimServer

from puzzle_client.__main__ import Summary, format_summary, parse_args, run
from puzzle_client.config import Settings

SETTINGS = Settings("http://puzzle.test", concurrency=8, retries=3, open_count=3, duration=0.2)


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


def test_las_opciones_pisan_la_configuracion():
    settings = parse_args(
        ["--k", "4", "--c", "16", "--duration", "10", "--url", "http://x"], SETTINGS
    )
    assert settings == Settings("http://x", 16, 3, 4, 10.0)


def test_sin_opciones_queda_la_configuracion():
    assert parse_args([], SETTINGS) == SETTINGS


def test_resumen():
    summary = Summary(30.0, Counter(UNI=4, LGN=1), 212.4, 3, 4.12)
    assert format_summary(summary) == (
        "Resueltos en 30.0 s: 5 (LGN 1, UNI 4)\n"
        "Peticiones/s: 212\n"
        "Cierre: 3 a medias terminados en 4.1 s (no cuentan)"
    )
