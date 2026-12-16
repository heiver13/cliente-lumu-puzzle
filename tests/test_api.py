import httpx
import pytest
import respx

from puzzle_client.api import ApiClient, NoCapacity, SessionClosed
from puzzle_client.config import Settings

BASE = "http://puzzle.test"


@pytest.fixture
async def api():
    async with ApiClient(
        Settings(BASE, concurrency=32, retries=3, open_count=8, duration=30, closing_timeout=60)
    ) as client:
        yield client


@pytest.fixture
def server():
    with respx.mock(base_url=BASE, assert_all_called=False) as mock:
        yield mock


async def test_start_devuelve_sesion_y_distribucion(api, server):
    server.get("/start").respond(json={"distribution": "LGN", "session_id": "abc"})
    assert await api.start() == ("abc", "LGN")


async def test_start_sin_cupo_lanza_no_capacity_sin_reintentar(api, server):
    route = server.get("/start").respond(503, json={"error": "too many open sessions"})
    with pytest.raises(NoCapacity):
        await api.start()
    assert route.call_count == 1


async def test_get_manda_la_sesion_en_la_url(api, server):
    route = server.get("/get/7", params={"session_id": "abc"}).respond(
        json={"id": 13, "word": "river"}
    )
    assert await api.get("abc", 7) == (13, "river")
    assert route.called


async def test_get_de_sesion_cerrada_lanza_session_closed_sin_reintentar(api, server):
    route = server.get("/get/0").respond(404, json={"error": "unknown session"})
    with pytest.raises(SessionClosed):
        await api.get("abc", 0)
    assert route.call_count == 1


async def test_get_reintenta_5xx_y_errores_de_red(api, server):
    route = server.get("/get/0")
    route.side_effect = [
        httpx.Response(500),
        httpx.ConnectError("caído"),
        httpx.Response(503),
        httpx.Response(200, json={"id": 1, "word": "owl"}),
    ]
    assert await api.get("abc", 0) == (1, "owl")
    assert route.call_count == 4


async def test_get_se_rinde_tras_3_reintentos_de_5xx(api, server):
    route = server.get("/get/0").respond(502)
    with pytest.raises(httpx.HTTPStatusError):
        await api.get("abc", 0)
    assert route.call_count == 4


async def test_get_se_rinde_tras_3_reintentos_de_red(api, server):
    route = server.get("/get/0").mock(side_effect=httpx.ReadTimeout("lento"))
    with pytest.raises(httpx.ReadTimeout):
        await api.get("abc", 0)
    assert route.call_count == 4


async def test_400_no_se_reintenta(api, server):
    route = server.get("/get/-1").respond(400)
    with pytest.raises(httpx.HTTPStatusError):
        await api.get("abc", -1)
    assert route.call_count == 1


@pytest.mark.parametrize("ok", [True, False])
async def test_submit_manda_sesion_y_palabras(api, server, ok):
    route = server.post(
        "/submit", json={"session_id": "abc", "words": ["tiger", "owl", "tiger"]}
    ).respond(json={"ok": ok})
    assert await api.submit("abc", ["tiger", "owl", "tiger"]) is ok
    assert route.called


async def test_submit_de_sesion_cerrada_lanza_session_closed(api, server):
    server.post("/submit").respond(404, json={"error": "unknown session"})
    with pytest.raises(SessionClosed):
        await api.submit("abc", ["a"])


async def test_submit_no_manda_una_lista_vacia(api, server):
    route = server.post("/submit").respond(json={"ok": False})
    with pytest.raises(ValueError):
        await api.submit("abc", [])
    assert not route.called


async def test_cuenta_cada_peticion_incluidos_los_reintentos(api, server):
    server.get("/get/0").side_effect = [
        httpx.Response(500),
        httpx.Response(200, json={"id": 0, "word": "a"}),
    ]
    await api.get("abc", 0)
    assert api.requests == 2
