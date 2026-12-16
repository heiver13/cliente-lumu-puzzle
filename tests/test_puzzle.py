import math

import pytest

from puzzle_client.puzzle import Puzzle


def test_take_n_avanza_de_uno_en_uno():
    p = Puzzle("s")
    assert [p.take_n() for _ in range(3)] == [0, 1, 2]


def test_una_pieza_repetida_no_cambia_nada():
    p = Puzzle("s")
    assert p.add(3, "tiger") is True
    assert p.add(3, "tiger") is False
    assert p.pieces == {3: "tiger"}


def test_con_huecos_no_se_envia():
    p = Puzzle("s")
    p.add(0, "a")
    p.add(2, "c")
    assert not p.has_no_gaps()
    assert not p.should_submit()


def test_vacio_no_se_envia():
    p = Puzzle("s")
    assert not p.should_submit()
    with pytest.raises(RuntimeError):
        p.start_submit()


def test_envia_todas_las_palabras_ordenadas_por_id_con_repetidas():
    p = Puzzle("s")
    for piece_id, word in [(2, "tiger"), (0, "tiger"), (1, "owl")]:
        p.add(piece_id, word)
    assert p.start_submit() == ["tiger", "owl", "tiger"]


def test_no_envia_dos_veces_a_la_vez():
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    assert not p.should_submit()


def test_ok_true_lo_marca_resuelto():
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    p.finish_submit(ok=True)
    assert p.solved
    assert not p.should_submit()


def test_ok_false_sin_piezas_nuevas_no_reenvia_lo_mismo():
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    p.finish_submit(ok=False)
    assert not p.solved
    assert not p.should_submit()


def test_pieza_que_llega_durante_el_envio_se_reenvia_al_fallar():
    # Llega el id 1 mientras el envío con solo el 0 está en vuelo.
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    p.add(1, "b")
    assert not p.should_submit()
    p.finish_submit(ok=False)
    assert p.should_submit()
    assert p.start_submit() == ["a", "b"]


def test_envio_cancelado_se_vuelve_a_enviar():
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    p.abort_submit()
    assert p.should_submit()
    assert p.start_submit() == ["a"]


def test_anota_cuando_se_abrio_y_cuando_llego_el_ok_true():
    p = Puzzle("s")
    p.add(0, "a")
    p.start_submit()
    p.finish_submit(ok=False)
    assert p.solved_at is None
    p.add(1, "b")
    p.start_submit()
    p.finish_submit(ok=True)
    assert p.opened_at <= p.solved_at


def mesa(veces: dict[int, int]) -> Puzzle:
    """Una mesa a la que cada id llegó las veces indicadas."""
    p = Puzzle("s")
    for piece_id, count in veces.items():
        for _ in range(count):
            p.add(piece_id, f"w{piece_id}")
    return p


def test_costo_sin_respuestas_es_infinito():
    assert Puzzle("s").cost() == math.inf


def test_costo_del_ejemplo():
    # A: 200 pedidos, faltan los ids 10 y 11, diez piezas vistas una vez: p = 0,05.
    a = mesa({**{i: 1 for i in range(10)}, 12: 190})
    assert a.cost() == pytest.approx(2 / 0.05 * (1 + 1 / 2))
    # B: 100 pedidos, falta el id 1, una pieza vista una vez: p = 0,01.
    b = mesa({0: 1, 2: 99})
    assert b.cost() == pytest.approx(1 / 0.01)
    assert a.cost() < b.cost()


def test_ninguna_vista_una_vez_usa_1_entre_pedidos_mas_1():
    sin_sueltas = mesa({0: 2, 2: 98})
    assert sin_sueltas.cost() == pytest.approx(101)
    assert sin_sueltas.cost() > mesa({0: 1, 2: 99}).cost()


def test_sin_huecos_falta_al_menos_una():
    assert mesa({0: 1, 1: 3}).cost() == pytest.approx(4)


def test_mas_pedidos_sin_piezas_nuevas_cuesta_mas():
    assert mesa({0: 1, 2: 50}).cost() < mesa({0: 1, 2: 500}).cost()
