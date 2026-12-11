"""Kleiner API-Client für die private UniFi-Protect-API.

Bewusst ohne Home-Assistant-Abhängigkeiten, damit er auch im Testskript
(tools/test_verbindung.py) läuft.
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

from .const import LOGIN_PATH, SENSORS_PATH

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=20)


class UniFiProtectError(Exception):
    """Allgemeiner Fehler."""


class CannotConnect(UniFiProtectError):
    """Konsole nicht erreichbar."""


class InvalidAuth(UniFiProtectError):
    """Benutzername oder Passwort falsch (oder 2FA aktiv)."""


class UniFiProtectClient:
    """Meldet sich an UniFi OS an und liest die Protect-Sensoren aus."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
        port: int = 443,
        verify_ssl: bool = False,
    ) -> None:
        self._session = session
        self._base = f"https://{host}:{port}" if port != 443 else f"https://{host}"
        self._username = username
        self._password = password
        self._ssl: bool | None = None if verify_ssl else False
        self._csrf: str | None = None
        self._logged_in = False

    async def login(self) -> None:
        """Anmeldung wie im Browser; die Session merkt sich das TOKEN-Cookie."""
        payload = {
            "username": self._username,
            "password": self._password,
            "rememberMe": True,
            "token": "",
        }
        try:
            async with self._session.post(
                self._base + LOGIN_PATH, json=payload, ssl=self._ssl, timeout=TIMEOUT
            ) as resp:
                if resp.status in (401, 403):
                    raise InvalidAuth(f"Login abgelehnt (HTTP {resp.status})")
                if resp.status == 499:
                    # UniFi OS antwortet mit 499, wenn 2FA verlangt wird
                    raise InvalidAuth("Für diesen Benutzer ist 2FA aktiv")
                if resp.status >= 400:
                    raise CannotConnect(f"Login fehlgeschlagen (HTTP {resp.status})")
                self._csrf = resp.headers.get("X-Updated-CSRF-Token") or resp.headers.get(
                    "X-CSRF-Token"
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(str(err)) from err
        self._logged_in = True

    async def _get(self, path: str, retry: bool = True) -> Any:
        if not self._logged_in:
            await self.login()
        headers = {"Accept": "application/json"}
        if self._csrf:
            headers["X-CSRF-Token"] = self._csrf
        try:
            async with self._session.get(
                self._base + path, headers=headers, ssl=self._ssl, timeout=TIMEOUT
            ) as resp:
                if resp.status == 401 and retry:
                    # Session abgelaufen -> neu anmelden, einmal wiederholen
                    self._logged_in = False
                    return await self._get(path, retry=False)
                if resp.status in (401, 403):
                    raise InvalidAuth(f"Zugriff verweigert (HTTP {resp.status})")
                if resp.status >= 400:
                    raise CannotConnect(f"{path}: HTTP {resp.status}")
                if updated := resp.headers.get("X-Updated-CSRF-Token"):
                    self._csrf = updated
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(str(err)) from err

    async def get_sensors(self) -> dict[str, dict[str, Any]]:
        """Alle Protect-Sensoren (roh), nach ID."""
        data = await self._get(SENSORS_PATH)
        if not isinstance(data, list):
            raise UniFiProtectError("Unerwartete Antwort von /sensors")
        return {s["id"]: s for s in data if isinstance(s, dict) and "id" in s}
