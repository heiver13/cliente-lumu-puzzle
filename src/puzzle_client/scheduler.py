"""Jefe de meseros: mantiene k rompecabezas abiertos y reparte las consultas en round-robin."""

from collections import deque
from typing import Protocol

from puzzle_client.api import NoCapacity, SessionClosed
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
        self.solved: list[Puzzle] = []

    async def fill(self) -> None:
        """Abre sesiones hasta tener k. Tras un 503 no abre más (fase 1 §8)."""
        while self._can_open and len(self._open) + self._opening < self._open_count:
            self._opening += 1
            try:
                session_id, distribution = await self._api.start()
            except NoCapacity:
                self._can_open = False
                return
            finally:
                self._opening -= 1
            self._open.append(Puzzle(session_id, distribution))

    async def step(self) -> bool:
        """Hace una consulta al rompecabezas en turno. False si no hay ninguno abierto."""
        if not self._open:
            return False
        puzzle = self._open[0]
        self._open.rotate(-1)
        try:
            piece_id, word = await self._api.get(puzzle.session_id, puzzle.take_n())
            puzzle.add(piece_id, word)
            while puzzle.should_submit():
                ok = await self._api.submit(puzzle.session_id, puzzle.start_submit())
                puzzle.finish_submit(ok)
                if ok:
                    self.solved.append(puzzle)
                    await self._replace(puzzle)
        except SessionClosed:
            # Mesa cerrada. Lo normal es un /get que estaba en vuelo cuando llegó el ok:true:
            # el rompecabezas ya salió de la lista y no hay nada que hacer.
            if puzzle in self._open:
                await self._replace(puzzle)
        return True

    async def _replace(self, puzzle: Puzzle) -> None:
        self._open.remove(puzzle)
        await self.fill()
