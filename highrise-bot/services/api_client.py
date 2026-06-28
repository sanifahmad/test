"""
API Client — async HTTP client for the Node.js Music Server
"""

import aiohttp
from utils.logger import Logger

log = Logger("APIClient")


class MusicServerClient:
    """Async HTTP client for communicating with the Node.js music server."""

    def __init__(self, base_url: str, api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = aiohttp.ClientTimeout(total=120)
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create the aiohttp session."""
        if self._session is None or self._session.closed:
            headers = {}
            if self.api_key:
                headers["X-Api-Key"] = self.api_key
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers=headers,
            )
        return self._session

    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        """Make an HTTP request and return JSON response."""
        url = f"{self.base_url}{path}"
        session = await self._get_session()

        try:
            async with session.request(method, url, **kwargs) as resp:
                data = await resp.json()
                if resp.status >= 400:
                    error_msg = data.get("error", f"HTTP {resp.status}")
                    log.error(f"{method} {path} -> {resp.status}: {error_msg}")
                    raise Exception(error_msg)
                return data
        except aiohttp.ClientError as e:
            log.error(f"Connection error: {e}")
            raise Exception(f"Cannot connect to music server: {e}")
        except Exception as e:
            if "Cannot connect" in str(e) or "HTTP" not in str(e):
                raise
            raise

    # ── Music Control ──

    async def play(self, query: str, requested_by: str = "Unknown") -> dict:
        """Play a song immediately or add to queue."""
        log.info(f"Play: \"{query}\" (by {requested_by})")
        return await self._request(
            "POST", "/api/play",
            json={"query": query, "requestedBy": requested_by},
        )

    async def add_to_queue(self, query: str, requested_by: str = "Unknown") -> dict:
        """Add a song to the queue."""
        log.info(f"Queue: \"{query}\" (by {requested_by})")
        return await self._request(
            "POST", "/api/queue",
            json={"query": query, "requestedBy": requested_by},
        )

    async def skip(self) -> dict:
        """Skip the current song."""
        log.info("Skip")
        return await self._request("POST", "/api/skip")

    async def set_volume(self, volume: int) -> dict:
        """Set stream volume (0-100)."""
        log.info(f"Volume: {volume}%")
        return await self._request(
            "POST", "/api/volume",
            json={"volume": volume},
        )

    async def shuffle(self) -> dict:
        """Shuffle the queue."""
        log.info("Shuffle")
        return await self._request("POST", "/api/shuffle")

    async def toggle_loop(self, mode: str | None = None) -> dict:
        """Toggle or set loop mode."""
        log.info(f"Loop: {mode or 'cycle'}")
        body = {"mode": mode} if mode else {}
        return await self._request("POST", "/api/loop", json=body)

    async def clear_queue(self) -> dict:
        """Clear the queue."""
        log.info("Clear queue")
        return await self._request("POST", "/api/clear")

    async def remove_from_queue(self, index: int) -> dict:
        """Remove a song from the queue by index."""
        log.info(f"Remove #{index}")
        return await self._request("DELETE", f"/api/queue/{index}")

    # ── Information ──

    async def now_playing(self) -> dict:
        """Get current song info."""
        return await self._request("GET", "/api/nowplaying")

    async def get_queue(self) -> dict:
        """Get the current queue."""
        return await self._request("GET", "/api/queue")

    async def search(self, query: str) -> dict:
        """Search YouTube for songs."""
        log.info(f"Search: \"{query}\"")
        return await self._request("GET", "/api/search", params={"q": query})

    async def get_lyrics(self, query: str = "") -> dict:
        """Fetch lyrics for a song."""
        log.info(f"Lyrics: \"{query or 'current song'}\"")
        params = {"q": query} if query else {}
        return await self._request("GET", "/api/lyrics", params=params)

    async def get_history(self, limit: int = 20) -> dict:
        """Get play history."""
        return await self._request("GET", "/api/history", params={"limit": limit})

    async def get_status(self) -> dict:
        """Get server status."""
        return await self._request("GET", "/api/status")

    # ── Dedicate ──

    async def dedicate(self, to: str, from_user: str) -> dict:
        """Dedicate the currently playing song to someone."""
        log.info(f"Dedicate: to {to} by {from_user}")
        return await self._request(
            "POST", "/api/dedicate", json={"to": to, "from": from_user}
        )

