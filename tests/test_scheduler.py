import asyncio

import pytest

from puzzle_client.api import NoCapacity, SessionClosed
from puzzle_client.scheduler import Scheduler
from puzzle_client.workers import serve_once


class FakeApi:
    """Servidor falso. La consulta n da el id orders[sesión][n] o, si no hay orden, n % L."""

    def __init__(self, *puzzles: list[str]) -> None:
        self._pending = list(puzzles)
        self.sessions: dict[str, list[str] | None] = {}
        self.started = 0
        self.gets: list[tuple[str, int]] = []
        self.gates: dict[tuple[str, int], asyncio.Event] = {}
        self.orders: dict[str, list[int]] = {}
        self.submits: list[tuple[str, list[str]]] = []

    async def start(self) -> tuple[str, str]:
        await asyncio.sleep(0)
        self.started += 1
        if not self._pending:
            raise NoCapacity
        session_id = f"s{len(self.sessions)}"
        self.sessions[session_id] = self._pending.pop(0)
        return session_id, "UNI"

    async def get(self, session_id: str, n: int) -> tuple[int, str]:
        self.gets.append((session_id, n))
        if gate := self.gates.get((session_id, n)):
            await gate.wait()
        await asyncio.sleep(0)
        words = self.sessions.get(session_id)
        if words is None:
            raise SessionClosed
        order = self.orders.get(session_id)
        piece_id = order[n] if order else n % len(words)
        return piece_id, words[piece_id]

    async def submit(self, session_id: str, words: list[str]) -> bool:
        self.submits.append((session_id, words))
        await asyncio.sleep(0)
        if self.sessions.get(session_id) is None:
            raise SessionClosed
        if words != self.sessions[session_id]:
            return False
        self.sessions[session_id] = None
        return True


def ids(puzzles):
    return [p.session_id for p in puzzles]


async def test_abre_k_sesiones():
    api = FakeApi(*[["a"]] * 5)
    await Scheduler(api, 3).fill()
    assert api.started == 3


async def test_reparte_en_round_robin_y_cada_rompecabezas_lleva_su_n():
    api = FakeApi(*[["a", "b", "c", "d", "e"]] * 3)
    scheduler = Scheduler(api, 3)
    await scheduler.fill()
    for _ in range(4):
        await serve_once(scheduler, api)
    assert api.gets == [("s0", 0), ("s1", 0), ("s2", 0), ("s0", 1)]


async def test_al_recibir_ok_true_abre_otra_sesion():
    api = FakeApi(["a", "b"], ["x", "y"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    for _ in range(3):
        await serve_once(scheduler, api)
    assert ids(scheduler.solved) == ["s0"]
    assert api.gets == [("s0", 0), ("s0", 1), ("s1", 0)]


async def test_salta_los_resueltos():
    api = FakeApi(["a"], ["x", "y", "z"], ["p", "q", "r"])
    scheduler = Scheduler(api, 2)
    await scheduler.fill()
    for _ in range(4):
        await serve_once(scheduler, api)
    assert ids(scheduler.solved) == ["s0"]
    assert api.gets == [("s0", 0), ("s1", 0), ("s2", 0), ("s1", 1)]


async def test_reenvia_si_llegan_piezas_durante_un_ok_false():
    api = FakeApi(["a", "b"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    real_submit = api.submit
    sent = []

    async def submit_lento(session_id, words):
        sent.append(words)
        if len(sent) == 1:
            # Mientras el primer envío está en vuelo llega la pieza 1.
            await serve_once(scheduler, api)
            return False
        return await real_submit(session_id, words)

    api.submit = submit_lento
    await serve_once(scheduler, api)
    assert sent == [["a"], ["a", "b"]]
    assert ids(scheduler.solved) == ["s0"]


async def test_tras_un_503_no_abre_mas_sesiones():
    api = FakeApi(["a"])
    scheduler = Scheduler(api, 2)
    await scheduler.fill()
    assert api.started == 2
    await serve_once(scheduler, api)
    assert ids(scheduler.solved) == ["s0"]
    assert api.started == 2
    assert await serve_once(scheduler, api) is False


async def test_un_get_en_vuelo_tras_el_ok_true_es_mesa_cerrada():
    api = FakeApi(["a"], ["x", "y"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    api.gates[("s0", 0)] = asyncio.Event()
    en_vuelo = asyncio.create_task(serve_once(scheduler, api))
    await asyncio.sleep(0)
    await serve_once(scheduler, api)  # n = 1 da el id 0: ok:true y se abre s1
    api.gates[("s0", 0)].set()
    assert await en_vuelo is True
    assert ids(scheduler.solved) == ["s0"]
    assert api.started == 2


async def test_sesion_cerrada_sin_ok_true_se_reemplaza_y_no_cuenta():
    api = FakeApi(["a", "b"], ["x", "y"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    api.sessions["s0"] = None
    await serve_once(scheduler, api)
    await serve_once(scheduler, api)
    assert scheduler.solved == []
    assert api.gets == [("s0", 0), ("s1", 0)]


async def test_dos_ok_true_a_la_vez_no_pasan_de_k():
    api = FakeApi(*[["a"]] * 6)
    scheduler = Scheduler(api, 2)
    await scheduler.fill()
    await asyncio.gather(serve_once(scheduler, api), serve_once(scheduler, api))
    assert ids(scheduler.solved) == ["s0", "s1"]
    assert api.started == 4


async def test_dos_meseros_completan_la_misma_mesa_y_sale_un_solo_submit():
    api = FakeApi(["a", "b"], ["x"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    # n = 0 da el id 1 (queda el hueco del 0); n = 1 y n = 2 traen los dos el id 0.
    api.orders["s0"] = [1, 0, 0]
    await serve_once(scheduler, api)
    api.gates[("s0", 1)] = asyncio.Event()
    api.gates[("s0", 2)] = asyncio.Event()
    meseros = asyncio.gather(serve_once(scheduler, api), serve_once(scheduler, api))
    await asyncio.sleep(0)
    api.gates[("s0", 1)].set()
    api.gates[("s0", 2)].set()
    await meseros
    assert api.submits == [("s0", ["a", "b"])]
    assert ids(scheduler.solved) == ["s0"]


# El reparto por su cuenta, sin meseros.


async def test_next_task_reparte_en_round_robin_con_un_n_por_rompecabezas():
    scheduler = Scheduler(FakeApi(*[["a"]] * 2), 2)
    await scheduler.fill()
    tasks = [await scheduler.next_task() for _ in range(3)]
    assert [(p.session_id, n) for p, n in tasks] == [("s0", 0), ("s1", 0), ("s0", 1)]


async def test_next_task_sin_mesas_ni_sesiones_por_abrir_da_none():
    scheduler = Scheduler(FakeApi(), 1)
    await scheduler.fill()
    assert await scheduler.next_task() is None


async def test_mark_solved_lo_cuenta_lo_saca_y_abre_otra():
    api = FakeApi(["a"], ["x"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    puzzle, _ = await scheduler.next_task()
    await scheduler.mark_solved(puzzle)
    assert ids(scheduler.solved) == ["s0"]
    nuevo, n = await scheduler.next_task()
    assert (nuevo.session_id, n) == ("s1", 0)


async def test_mark_closed_reemplaza_sin_contar():
    api = FakeApi(["a"], ["x"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    puzzle, _ = await scheduler.next_task()
    await scheduler.mark_closed(puzzle)
    assert scheduler.solved == []
    nuevo, _ = await scheduler.next_task()
    assert nuevo.session_id == "s1"


async def test_mark_closed_de_una_mesa_ya_resuelta_no_hace_nada():
    api = FakeApi(["a"], ["x"], ["y"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    puzzle, _ = await scheduler.next_task()
    await scheduler.mark_solved(puzzle)
    await scheduler.mark_closed(puzzle)
    assert api.started == 2


async def test_next_task_espera_la_sesion_que_se_esta_abriendo():
    # Con k = 1, entre el ok:true y el /start de reemplazo no hay mesas abiertas.
    # Un mesero que pide trabajo en ese momento debe esperar, no irse.
    api = FakeApi(["a"], ["x"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    puzzle, _ = await scheduler.next_task()
    reemplazo = asyncio.create_task(scheduler.mark_solved(puzzle))
    await asyncio.sleep(0)
    nuevo, _ = await scheduler.next_task()
    await reemplazo
    assert nuevo.session_id == "s1"


async def test_un_start_en_vuelo_al_corte_se_registra_para_cerrarlo():
    api = FakeApi(["a"])
    scheduler = Scheduler(api, 1)
    abriendo = asyncio.create_task(scheduler.fill())
    await asyncio.sleep(0)
    abriendo.cancel()
    with pytest.raises(asyncio.CancelledError):
        await abriendo
    puzzle, _ = await scheduler.next_task()
    assert puzzle.session_id == "s0"


async def test_tras_stop_opening_no_abre_mas():
    api = FakeApi(["a"], ["x"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    scheduler.stop_opening()
    puzzle, _ = await scheduler.next_task()
    await scheduler.mark_solved(puzzle)
    assert api.started == 1
    assert await scheduler.next_task() is None


async def test_un_404_que_llega_antes_que_el_ok_true_del_mismo_envio():
    # El servidor cierra la sesión al procesar el /submit, pero la respuesta ok:true
    # llega después que el 404 de otro mesero que consultaba la misma mesa.
    api = FakeApi(["a", "b"], ["x"], ["y"])
    scheduler = Scheduler(api, 1)
    await scheduler.fill()
    api.orders["s0"] = [0, 1, 0]
    respuesta = asyncio.Event()

    async def submit_lento(session_id, words):
        api.sessions[session_id] = None
        await respuesta.wait()
        return True

    await serve_once(scheduler, api)
    api.submit = submit_lento
    enviando = asyncio.create_task(serve_once(scheduler, api))  # n = 1 completa la mesa
    await asyncio.sleep(0)
    await serve_once(scheduler, api)  # n = 2: 404, mesa cerrada
    respuesta.set()
    await enviando
    assert ids(scheduler.solved) == ["s0"]
    assert api.started == 2


async def test_en_el_final_todos_van_a_la_mesa_mas_barata_sin_abrir_mas():
    api = FakeApi(["a", "b"], ["x", "y"], ["p"])
    scheduler = Scheduler(api, 2)
    await scheduler.fill()
    s0, _ = await scheduler.next_task()
    s1, _ = await scheduler.next_task()
    s0.add(0, "a")  # una pieza vista una vez: costo finito
    scheduler.start_endgame()
    tasks = [await scheduler.next_task() for _ in range(3)]
    assert [(p.session_id, n) for p, n in tasks] == [("s0", 1), ("s0", 2), ("s0", 3)]
    await scheduler.mark_solved(s0)
    assert api.started == 2
