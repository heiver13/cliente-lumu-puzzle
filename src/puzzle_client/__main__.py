"""Resuelve rompecabezas durante una ventana y después cierra los que quedaron a medias.

Uso: python -m puzzle_client [--k K] [--c C] [--duration S] [--url URL] [--endgame S]
"""

import argparse
import asyncio
import statistics
import time
from collections import Counter
from collections.abc import Coroutine
from dataclasses import dataclass, field, replace

from puzzle_client.api import ApiClient
from puzzle_client.config import Settings, load_settings
from puzzle_client.scheduler import Scheduler
from puzzle_client.workers import run_workers


@dataclass(frozen=True)
class Summary:
    window: float
    by_type: Counter[str]
    requests_per_second: float
    closed: int
    closing: float
    left_open: int = 0
    error: str | None = None
    # Segundos desde que se abrió cada mesa hasta su ok:true, por tipo. Solo las de la ventana.
    time_to_solve: dict[str, list[float]] = field(default_factory=dict)
    tail: float = 0.0
    tail_solved: int = 0

    @property
    def solved(self) -> int:
        return self.by_type.total()


async def run(api: ApiClient, settings: Settings) -> Summary:
    scheduler = Scheduler(api, settings.open_count)
    started = time.monotonic()
    endgame = None
    if settings.endgame > 0:
        endgame = asyncio.get_running_loop().call_later(
            max(settings.duration - settings.endgame, 0), scheduler.start_endgame
        )
    error = await _run_for(settings.duration, _open_and_serve(scheduler, api, settings))
    if endgame:
        endgame.cancel()
    window_end = time.monotonic()
    window = window_end - started
    solved = len(scheduler.solved)
    tail_solved = sum(p.solved_at >= window_end - settings.tail for p in scheduler.solved)
    time_to_solve: dict[str, list[float]] = {}
    for puzzle in scheduler.solved:
        time_to_solve.setdefault(puzzle.distribution, []).append(
            puzzle.solved_at - puzzle.opened_at
        )
    requests = api.requests

    # Fase 1 §8: las sesiones a medias se terminan hasta ok:true, fuera del conteo,
    # o la siguiente corrida puede chocar con el tope de 100.
    scheduler.stop_opening()
    closing_started = time.monotonic()
    closing_error = await _run_for(
        settings.closing_timeout, run_workers(scheduler, api, settings.concurrency)
    )
    return Summary(
        window=window,
        by_type=Counter(p.distribution for p in scheduler.solved[:solved]),
        requests_per_second=requests / window,
        closed=len(scheduler.solved) - solved,
        closing=time.monotonic() - closing_started,
        left_open=scheduler.open_puzzles,
        error=_describe(error or closing_error),
        time_to_solve=time_to_solve,
        tail=settings.tail,
        tail_solved=tail_solved,
    )


async def _open_and_serve(scheduler: Scheduler, api: ApiClient, settings: Settings) -> None:
    await scheduler.fill()
    await run_workers(scheduler, api, settings.concurrency)


async def _run_for(seconds: float, work: Coroutine[None, None, None]) -> Exception | None:
    """Corre work hasta que termine o pasen seconds. Devuelve el error que lo detuvo, si hubo.

    Un error no aborta la corrida: lo resuelto hasta ese momento cuenta y el cierre se intenta.
    """
    try:
        async with asyncio.timeout(seconds):
            await work
    except TimeoutError:
        pass
    except Exception as error:
        return error
    return None


def _describe(error: BaseException | None) -> str | None:
    if error is None:
        return None
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    return f"{type(error).__name__}: {error}"


def parse_args(argv: list[str] | None, settings: Settings) -> Settings:
    parser = argparse.ArgumentParser(prog="python -m puzzle_client")
    parser.add_argument("--k", type=int, help="rompecabezas abiertos a la vez")
    parser.add_argument("--c", type=int, help="peticiones en curso (meseros)")
    parser.add_argument("--duration", type=float, help="segundos de la ventana")
    parser.add_argument("--url", help="URL del servicio puzzle")
    parser.add_argument("--endgame", type=float, help="segundos finales con el final concentrado")
    args = parser.parse_args(argv)
    given = {
        "open_count": args.k,
        "concurrency": args.c,
        "duration": args.duration,
        "base_url": args.url,
        "endgame": args.endgame,
    }
    return replace(settings, **{name: v for name, v in given.items() if v is not None})


def format_summary(summary: Summary) -> str:
    by_type = ", ".join(f"{name} {count}" for name, count in sorted(summary.by_type.items()))
    lines = [
        f"Resueltos en {summary.window:.1f} s: {summary.solved} ({by_type or 'ninguno'})"
        f" · en los últimos {summary.tail:.0f} s: {summary.tail_solved}",
        f"Peticiones/s: {summary.requests_per_second:.0f}",
        f"Cierre: {summary.closed} a medias terminados en {summary.closing:.1f} s (no cuentan)",
    ]
    if summary.time_to_solve:
        times = " · ".join(
            f"{name} mín {min(t):.1f} s, mediana {statistics.median(t):.1f} s"
            for name, t in sorted(summary.time_to_solve.items())
        )
        lines.append(f"Hasta ok:true: {times}")
    if summary.left_open:
        lines.append(
            f"Quedaron {summary.left_open} sesiones abiertas: reinicia el servicio antes de"
            " la siguiente corrida (fase 1 §4)"
        )
    if summary.error:
        lines.append(f"Error: {summary.error}")
    return "\n".join(lines)


async def main(argv: list[str] | None = None) -> int:
    settings = parse_args(argv, load_settings())
    async with ApiClient(settings) as api:
        summary = await run(api, settings)
    print(format_summary(summary))
    return 1 if summary.error or summary.left_open else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
