"""Meseros: cada uno pide trabajo al Scheduler, consulta la pieza y envía si toca."""

import asyncio

from puzzle_client.api import SessionClosed
from puzzle_client.scheduler import Api, Scheduler


async def serve_once(scheduler: Scheduler, api: Api) -> bool:
    """Un viaje de un mesero. False si no hay ningún rompecabezas abierto."""
    task = await scheduler.next_task()
    if task is None:
        return False
    puzzle, n = task
    try:
        piece_id, word = await api.get(puzzle.session_id, n)
        puzzle.add(piece_id, word)
        while puzzle.should_submit():
            try:
                ok = await api.submit(puzzle.session_id, puzzle.start_submit())
            except asyncio.CancelledError:
                puzzle.abort_submit()
                raise
            puzzle.finish_submit(ok)
            if ok:
                await scheduler.mark_solved(puzzle)
    except SessionClosed:
        await scheduler.mark_closed(puzzle)
    return True


async def run_workers(scheduler: Scheduler, api: Api, count: int) -> None:
    """Lanza count meseros (C). Terminan cuando no queda ningún rompecabezas abierto.

    Cada mesero tiene a lo sumo una petición en curso, así que el tope de C sale
    de cuántos hay (fase 1 §4). Un error que sobrevive a los reintentos de ApiClient
    cancela a todos y se propaga: en la fase 1 no hubo errores en unas 300.000
    consultas (§3).
    """
    async with asyncio.TaskGroup() as group:
        for _ in range(count):
            group.create_task(_serve(scheduler, api))


async def _serve(scheduler: Scheduler, api: Api) -> None:
    while await serve_once(scheduler, api):
        pass
