"""Jefe de meseros: mantiene k rompecabezas abiertos y reparte las consultas en round-robin.

No consulta ni envía piezas: eso lo hacen los meseros (workers.py).
"""

import asyncio
import contextlib
from collections import deque
from typing import Protocol

from puzzle_client.api import NoCapacity
from puzzle_client.puzzle import Puzzle


class Api(Protocol):
    async def start(self) -> tuple[str, str]: ...
    async def get(self, session_id: str, n: int) -> tuple[int, str]: ...
    async def submit(self, session_id: str, words: list[str]) -> bool: ...


class Scheduler:
    def __init__(self, api: Api, open_count: int) -> None:
        self._api = api
        self._open_count = open_count
        self._open: deque[Puzzle] = deque()
        self._opening = 0
        self._can_open = True
        self._endgame = False
        self._changed = asyncio.Condition()
        self.solved: list[Puzzle] = []

    async def fill(self) -> None:
        """Abre sesiones hasta tener k. Tras un 503 no abre más (fase 1 §8)."""
        while self._can_open and len(self._open) + self._opening < self._open_count:
            self._opening += 1
            start = asyncio.ensure_future(self._api.start())
            try:
                session_id, distribution = await asyncio.shield(start)
            except asyncio.CancelledError:
                # El corte llegó con el /start en vuelo. La sesión se abre igual en el
                # servidor: si no la registro, queda abandonada y ocupa cupo (fase 1 §4).
                with contextlib.suppress(NoCapacity):
                    self._open.append(Puzzle(*await start))
                raise
            except NoCapacity:
                self._can_open = False
                return
            else:
                self._open.append(Puzzle(session_id, distribution))
            finally:
                self._opening -= 1
                async with self._changed:
                    self._changed.notify_all()

    @property
    def open_puzzles(self) -> int:
        return len(self._open)

    def stop_opening(self) -> None:
        """Corte: el jefe no sienta más. Las mesas abiertas siguen hasta ok:true."""
        self._can_open = False

    def start_endgame(self) -> None:
        """Últimos segundos: todos los meseros a la mesa más barata de cerrar, sin abrir más.

        Una mesa abierta ahora no tiene respuestas, cuesta infinito y nadie la atendería
        antes del corte: solo alargaría el cierre.
        """
        self._endgame = True
        self.stop_opening()

    async def next_task(self) -> tuple[Puzzle, int] | None:
        """Da el rompecabezas en turno y su siguiente n.

        Si no hay ninguno abierto pero se está abriendo una sesión, la espera.
        None si no queda ninguno abierto ni por abrir.
        """
        async with self._changed:
            await self._changed.wait_for(lambda: self._open or not self._opening)
        if not self._open:
            return None
        if self._endgame:
            puzzle = min(self._open, key=Puzzle.cost)
        else:
            puzzle = self._open[0]
            self._open.rotate(-1)
        return puzzle, puzzle.take_n()

    async def mark_solved(self, puzzle: Puzzle) -> None:
        """Cuenta el ok:true. La mesa puede haber salido ya: el servidor la cierra al procesar el
        /submit, y el 404 de otro mesero puede llegar antes que esta respuesta."""
        self.solved.append(puzzle)
        if puzzle in self._open:
            await self._replace(puzzle)

    async def mark_closed(self, puzzle: Puzzle) -> None:
        """Mesa cerrada (404). Lo normal es un /get que estaba en vuelo cuando llegó el ok:true:
        el rompecabezas ya salió de la lista y no hay nada que hacer."""
        if puzzle in self._open:
            await self._replace(puzzle)

    async def _replace(self, puzzle: Puzzle) -> None:
        self._open.remove(puzzle)
        await self.fill()
