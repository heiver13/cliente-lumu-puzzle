"""Llamadas HTTP al servicio puzzle. No guarda estado de los rompecabezas."""

import httpx

from puzzle_client.config import Settings


class SessionClosed(Exception):
    """404: la sesión está cerrada (fase 1 §2).

    No es un fallo: es normal en un /get que estaba en vuelo cuando otra
    petición recibió ok:true. Quien la reciba debe tratarla como mesa cerrada.
    """


class NoCapacity(Exception):
    """503 de /start: el servidor ya tiene 100 sesiones abiertas."""


class ApiClient:
    def __init__(self, settings: Settings) -> None:
        c = settings.concurrency
        self._http = httpx.AsyncClient(
            base_url=settings.base_url,
            limits=httpx.Limits(max_connections=c, max_keepalive_connections=c),
        )
        self._retries = settings.retries
        self.requests = 0

    async def __aenter__(self) -> ApiClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._http.aclose()

    async def start(self) -> tuple[str, str]:
        """Devuelve (session_id, distribution)."""
        data = (await self._send("GET", "/start")).json()
        return data["session_id"], data["distribution"]

    async def get(self, session_id: str, n: int) -> tuple[int, str]:
        """Devuelve (id, palabra) de la consulta n."""
        data = (await self._send("GET", f"/get/{n}", params={"session_id": session_id})).json()
        return data["id"], data["word"]

    async def submit(self, session_id: str, words: list[str]) -> bool:
        # Fase 1 §2: una lista vacía da ok:false, igual que una solución mal ordenada.
        if not words:
            raise ValueError("no se envía una lista de palabras vacía")
        response = await self._send(
            "POST", "/submit", json={"session_id": session_id, "words": words}
        )
        return response.json()["ok"]

    async def _send(self, method: str, url: str, **kwargs) -> httpx.Response:
        for attempt in range(self._retries + 1):
            last = attempt == self._retries
            self.requests += 1
            try:
                response = await self._http.request(method, url, **kwargs)
            except httpx.TransportError:
                if last:
                    raise
                continue
            if response.status_code == 404:
                raise SessionClosed(url)
            if response.status_code == 503 and url == "/start":
                raise NoCapacity
            if response.is_server_error and not last:
                continue
            response.raise_for_status()
            return response
