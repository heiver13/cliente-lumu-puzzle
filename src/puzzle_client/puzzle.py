"""Estado de un rompecabezas. No toca la red."""

import math
import time
from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Puzzle:
    session_id: str
    distribution: str | None = None
    pieces: dict[int, str] = field(default_factory=dict)
    # Cuántas veces llegó cada id: el costo lo usa para estimar lo que falta.
    seen: Counter[int] = field(default_factory=Counter)
    next_n: int = 0
    solved: bool = False
    submitting: bool = False
    # Piezas que había en el último /submit. Si al volver un ok:false hay más,
    # hay que reenviar aunque no llegue otro id nuevo.
    submitted_count: int = 0
    opened_at: float = field(default_factory=time.monotonic)
    solved_at: float | None = None

    def take_n(self) -> int:
        n = self.next_n
        self.next_n += 1
        return n

    def add(self, piece_id: int, word: str) -> bool:
        """Guarda la pieza. Devuelve True si el id es nuevo."""
        self.seen[piece_id] += 1
        if piece_id in self.pieces:
            return False
        self.pieces[piece_id] = word
        return True

    def cost(self) -> float:
        """Pedidos esperados para cerrar la mesa.

        Faltan g piezas: los huecos, o al menos una por encima del id más alto. La probabilidad
        de que un pedido traiga una nueva se estima con las piezas vistas una sola vez
        (Good-Turing); si no hay ninguna, con 1 / (pedidos + 1). Con g piezas igual de raras,
        juntarlas cuesta (g / p) · (1 + 1/2 + … + 1/g) pedidos. Sin respuestas no hay datos.
        """
        if not self.pieces:
            return math.inf
        requests = self.seen.total()
        singles = sum(1 for count in self.seen.values() if count == 1)
        p = singles / requests if singles else 1 / (requests + 1)
        missing = max(max(self.pieces) + 1 - len(self.pieces), 1)
        return missing / p * sum(1 / i for i in range(1, missing + 1))

    def has_no_gaps(self) -> bool:
        return bool(self.pieces) and len(self.pieces) == max(self.pieces) + 1

    def should_submit(self) -> bool:
        return (
            not self.solved
            and not self.submitting
            and self.has_no_gaps()
            and len(self.pieces) != self.submitted_count
        )

    def start_submit(self) -> list[str]:
        """Marca el envío en curso y devuelve las palabras ordenadas por id."""
        if not self.should_submit():
            raise RuntimeError("el rompecabezas no está listo para enviar")
        self.submitting = True
        self.submitted_count = len(self.pieces)
        return [self.pieces[i] for i in range(self.submitted_count)]

    def abort_submit(self) -> None:
        """El envío se canceló sin respuesta: hay que volver a enviar."""
        self.submitting = False
        self.submitted_count = 0

    def finish_submit(self, ok: bool) -> None:
        self.submitting = False
        if ok:
            self.solved = True
            self.solved_at = time.monotonic()
