"""Meseros: cada uno pide trabajo al Scheduler, consulta la pieza y envía si toca."""

from puzzle_client.api import SessionClosed
from puzzle_client.scheduler import Api, Scheduler


async def serve_once(scheduler: Scheduler, api: Api) -> bool:
    """Un viaje de un mesero. False si no hay ningún rompecabezas abierto."""
    task = scheduler.next_task()
    if task is None:
        return False
    puzzle, n = task
    try:
        piece_id, word = await api.get(puzzle.session_id, n)
        puzzle.add(piece_id, word)
        while puzzle.should_submit():
            ok = await api.submit(puzzle.session_id, puzzle.start_submit())
            puzzle.finish_submit(ok)
            if ok:
                await scheduler.mark_solved(puzzle)
    except SessionClosed:
        await scheduler.mark_closed(puzzle)
    return True
