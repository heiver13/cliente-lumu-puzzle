import pytest

from puzzle_client.config import Settings, load_settings

ENV = """\
# comentario
PUZZLE_BASE_URL=http://puzzle.test

PUZZLE_CONCURRENCY=32
PUZZLE_RETRIES=3
PUZZLE_OPEN=8
PUZZLE_DURATION=30
PUZZLE_CLOSING_TIMEOUT=60
PUZZLE_ENDGAME=3
PUZZLE_TAIL=4
"""


@pytest.fixture(autouse=True)
def entorno_limpio(monkeypatch):
    for name in (
        "PUZZLE_BASE_URL",
        "PUZZLE_CONCURRENCY",
        "PUZZLE_RETRIES",
        "PUZZLE_OPEN",
        "PUZZLE_DURATION",
        "PUZZLE_CLOSING_TIMEOUT",
        "PUZZLE_ENDGAME",
        "PUZZLE_TAIL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_lee_el_archivo(tmp_path):
    path = tmp_path / ".env"
    path.write_text(ENV)
    assert load_settings(path) == Settings("http://puzzle.test", 32, 3, 8, 30.0, 60.0, 3.0, 4.0)


def test_el_entorno_tiene_prioridad(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text(ENV)
    monkeypatch.setenv("PUZZLE_CONCURRENCY", "24")
    assert load_settings(path).concurrency == 24


def test_falta_una_variable(tmp_path):
    path = tmp_path / ".env"
    path.write_text("PUZZLE_BASE_URL=http://puzzle.test\n")
    with pytest.raises(KeyError, match="PUZZLE_CONCURRENCY"):
        load_settings(path)
