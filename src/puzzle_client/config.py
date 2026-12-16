"""Configuración leída de .env. Una variable del entorno tiene prioridad sobre el archivo."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    base_url: str
    concurrency: int
    retries: int
    open_count: int
    duration: float


def load_settings(path: Path = Path(".env")) -> Settings:
    values = {**_read_env_file(path), **os.environ}
    return Settings(
        base_url=values["PUZZLE_BASE_URL"],
        concurrency=int(values["PUZZLE_CONCURRENCY"]),
        retries=int(values["PUZZLE_RETRIES"]),
        open_count=int(values["PUZZLE_OPEN"]),
        duration=float(values["PUZZLE_DURATION"]),
    )


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values
