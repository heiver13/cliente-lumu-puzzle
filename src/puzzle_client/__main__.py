"""Resuelve rompecabezas durante una ventana y después cierra los que quedaron a medias.

Uso: python -m puzzle_client [--k K] [--c C] [--duration S] [--url URL]
"""

import argparse
import asyncio
import time
from collections import Counter
from dataclasses import dataclass, replace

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

    @property
    def solved(self) -> int:
        return self.by_type.total()


async def run(api: ApiClient, settings: Settings) -> Summary:
    scheduler = Scheduler(api, settings.open_count)
    started = time.monotonic()
    try:
        async with asyncio.timeout(settings.duration):
            await scheduler.fill()
            await run_workers(scheduler, api, settings.concurrency)
    except TimeoutError:
        pass
    window = time.monotonic() - started
    solved = len(scheduler.solved)
    requests = api.requests

    # Fase 1 §8: las sesiones a medias se terminan hasta ok:true, fuera del conteo,
    # o la siguiente corrida puede chocar con el tope de 100.
    scheduler.stop_opening()
    closing_started = time.monotonic()
    await run_workers(scheduler, api, settings.concurrency)
    return Summary(
        window=window,
        by_type=Counter(p.distribution for p in scheduler.solved[:solved]),
        requests_per_second=requests / window,
        closed=len(scheduler.solved) - solved,
        closing=time.monotonic() - closing_started,
    )


def parse_args(argv: list[str] | None, settings: Settings) -> Settings:
    parser = argparse.ArgumentParser(prog="python -m puzzle_client")
    parser.add_argument("--k", type=int, help="rompecabezas abiertos a la vez")
    parser.add_argument("--c", type=int, help="peticiones en curso (meseros)")
    parser.add_argument("--duration", type=float, help="segundos de la ventana")
    parser.add_argument("--url", help="URL del servicio puzzle")
    args = parser.parse_args(argv)
    given = {
        "open_count": args.k,
        "concurrency": args.c,
        "duration": args.duration,
        "base_url": args.url,
    }
    return replace(settings, **{name: v for name, v in given.items() if v is not None})


def format_summary(summary: Summary) -> str:
    by_type = ", ".join(f"{name} {count}" for name, count in sorted(summary.by_type.items()))
    return "\n".join(
        [
            f"Resueltos en {summary.window:.1f} s: {summary.solved} ({by_type or 'ninguno'})",
            f"Peticiones/s: {summary.requests_per_second:.0f}",
            f"Cierre: {summary.closed} a medias terminados en {summary.closing:.1f} s (no cuentan)",
        ]
    )


async def main(argv: list[str] | None = None) -> None:
    settings = parse_args(argv, load_settings())
    async with ApiClient(settings) as api:
        print(format_summary(await run(api, settings)))


if __name__ == "__main__":
    asyncio.run(main())
