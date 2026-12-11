"""Einrichtungsassistent.

Ablauf (jeder Schritt prüft sofort und erklärt Fehler verständlich):
  1. Willkommen   – was man braucht
  2. Konsole      – Adresse eingeben, wird bereinigt und auf Erreichbarkeit geprüft
  3. Anmeldung    – lokaler Benutzer, Fehler werden genau unterschieden
  4. Fertig       – gefundene Sensoren anzeigen, Abfrageintervall wählen
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit, urlparse

import aiohttp
try:  # Home Assistant 2026.x: probatio ersetzt voluptuous (gleiche Schreibweise)
    import probatio as vol
except ImportError:  # pragma: no cover - ältere Home-Assistant-Versionen
    import voluptuous as vol  # type: ignore[no-redef, unused-ignore]

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

if TYPE_CHECKING:  # nur für Typangaben; zur Laufzeit werden nur .ip / .ssdp_location gelesen
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
    from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo

from . import ProtectConfigEntry, create_client
from .api import (
    CannotConnect,
    InvalidAuth,
    NoPermission,
    NotUniFiOS,
    ProtectNotFound,
    TwoFactorRequired,
    check_reachable,
    probe_protect,
)
from .const import (
    CONF_SCAN_INTERVAL,
    CONF_VERIFY_SSL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

CLOUD_HOSTS = ("ui.com", "unifi.ui.com", "account.ui.com")
# Offizielle Integrationen, aus denen die Adresse der Konsole übernommen werden kann
KNOWN_UNIFI_DOMAINS = ("unifiprotect", "unifi")

INTERVAL_SELECTOR = NumberSelector(
    NumberSelectorConfig(
        min=MIN_SCAN_INTERVAL,
        max=300,
        step=5,
        unit_of_measurement="s",
        mode=NumberSelectorMode.SLIDER,
    )
)


def parse_host(raw: str) -> tuple[str, int] | None:
    """Macht aus fast jeder Eingabe Host + Port.

    '192.168.1.1', ' https://192.168.1.1/protect/dashboard ', '192.168.1.1:8443',
    'unifi.local' ... -> ('192.168.1.1', 443) usw. None bei unbrauchbarer Eingabe.
    """
    text = (raw or "").strip()
    if not text:
        return None
    if "://" not in text:
        text = "https://" + text
    try:
        parts = urlsplit(text)
        host = parts.hostname
        port = parts.port or DEFAULT_PORT
    except ValueError:
        return None
    if not host or " " in host:
        return None
    return host, port


def _error_key(err: Exception) -> str:
    """Ordnet Ausnahmen den Fehlertexten im Assistenten zu (spezielle zuerst)."""
    for exc_type, key in (
        (TwoFactorRequired, "two_factor"),
        (NoPermission, "no_permission"),
        (InvalidAuth, "invalid_auth"),
        (NotUniFiOS, "not_unifi_os"),
        (ProtectNotFound, "protect_not_found"),
        (CannotConnect, "cannot_connect"),
    ):
        if isinstance(err, exc_type):
            return key
    return "unknown"


class ProtectSensorsConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {CONF_VERIFY_SSL: False}
        self._sensors: dict[str, dict[str, Any]] = {}

    async def _try_login(self, data: dict[str, Any]) -> str | None:
        """Meldet sich an und liest die Sensoren. Gibt Fehler-Schlüssel oder None zurück."""
        try:
            self._sensors = await create_client(self.hass, data).get_sensors()
        except Exception as err:  # noqa: BLE001 - jeder Fehler soll verständlich gemeldet werden
            return _error_key(err)
        return None

    async def _check_host(self, raw: str) -> tuple[dict[str, str], str, int]:
        """Bereinigt die Eingabe und prüft, ob unter der Adresse etwas antwortet."""
        parsed = parse_host(raw)
        if parsed is None:
            return {CONF_HOST: "invalid_host"}, "", 0
        host, port = parsed
        if host.endswith(CLOUD_HOSTS):
            return {CONF_HOST: "cloud_address"}, host, port
        try:
            await check_reachable(async_get_clientsession(self.hass, verify_ssl=False), host, port)
        except (CannotConnect, aiohttp.ClientError):
            return {CONF_HOST: "cannot_connect"}, host, port
        return {}, host, port

    def _known_unifi_host(self) -> str | None:
        """IP aus der offiziellen UniFi-Protect- oder UniFi-Network-Integration."""
        for domain in KNOWN_UNIFI_DOMAINS:
            for entry in self.hass.config_entries.async_entries(domain):
                if host := entry.data.get(CONF_HOST):
                    return str(host)
        return None

    # ── Automatisch gefunden (DHCP / SSDP) ──────────────────────────────────
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        return await self._async_discovered(discovery_info.ip)

    async def async_step_ssdp(self, discovery_info: SsdpServiceInfo) -> ConfigFlowResult:
        host = urlparse(discovery_info.ssdp_location or "").hostname
        if not host:
            return self.async_abort(reason="not_unifi_os")
        return await self._async_discovered(host)

    async def _async_discovered(self, host: str) -> ConfigFlowResult:
        await self.async_set_unique_id(host)
        self._abort_if_unique_id_configured()
        if any(e.data.get(CONF_HOST) == host for e in self._async_current_entries()):
            return self.async_abort(reason="already_configured")
        # Nur echte Konsolen mit Protect melden, keine Access Points o. Ä.
        if not await probe_protect(async_get_clientsession(self.hass, verify_ssl=False), host):
            return self.async_abort(reason="not_unifi_os")
        self._data.update({CONF_HOST: host, CONF_PORT: DEFAULT_PORT})
        self.context["title_placeholders"] = {"host": host}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self.async_step_credentials()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={"host": self._data[CONF_HOST]},
            last_step=False,
        )

    # 1 ── Willkommen ──────────────────────────────────────────────────────────
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self.async_step_console()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}), last_step=False)

    # 2 ── Konsole ─────────────────────────────────────────────────────────────
    async def async_step_console(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if parsed := parse_host(user_input[CONF_HOST]):
                # schon eingerichtet? Dann gar nicht erst verbinden
                await self.async_set_unique_id(parsed[0])
                self._abort_if_unique_id_configured()
            errors, host, port = await self._check_host(user_input[CONF_HOST])
            if not errors:
                self._data.update({CONF_HOST: host, CONF_PORT: port})
                return await self.async_step_credentials()

        suggested = user_input
        if suggested is None and (known := self._known_unifi_host()):
            suggested = {CONF_HOST: known}
        return self.async_show_form(
            step_id="console",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): TextSelector()}), suggested
            ),
            errors=errors,
            last_step=False,
        )

    # 3 ── Anmeldung ───────────────────────────────────────────────────────────
    async def async_step_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**self._data, CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                    CONF_PASSWORD: user_input[CONF_PASSWORD]}
            if error := await self._try_login(data):
                errors["base"] = error
            else:
                self._data = data
                return await self.async_step_finish()

        return self.async_show_form(
            step_id="credentials",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_USERNAME): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.TEXT, autocomplete="username")
                        ),
                        vol.Required(CONF_PASSWORD): TextSelector(
                            TextSelectorConfig(
                                type=TextSelectorType.PASSWORD, autocomplete="current-password"
                            )
                        ),
                    }
                ),
                {CONF_USERNAME: user_input[CONF_USERNAME]} if user_input else None,
            ),
            errors=errors,
            description_placeholders={"host": self._data[CONF_HOST]},
            last_step=False,
        )

    # 4 ── Fertig ──────────────────────────────────────────────────────────────
    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=f"Protect Sensor Bridge ({self._data[CONF_HOST]})",
                data=self._data,
                options={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])},
            )

        if self._sensors:
            lines = []
            for sensor in sorted(self._sensors.values(), key=lambda s: s.get("name") or ""):
                icon = "🟢" if sensor.get("state") == "CONNECTED" else "🔴"
                name = sensor.get("name") or sensor.get("id")
                model = sensor.get("marketName") or sensor.get("type") or "Sensor"
                lines.append(f"{icon} **{name}** – {model}")
            sensor_list = "\n".join(f"- {line}" for line in lines)
            step_id = "finish"
        else:
            sensor_list = ""
            step_id = "finish_empty"

        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): INTERVAL_SELECTOR}
            ),
            description_placeholders={
                "count": str(len(self._sensors)),
                "sensor_list": sensor_list,
            },
            last_step=True,
        )

    async def async_step_finish_empty(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_finish(user_input)

    # ── Neu konfigurieren: Adresse/Benutzer ändern, ohne etwas zu verlieren ──
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, host, port = await self._check_host(user_input[CONF_HOST])
            if not errors and any(
                other.unique_id == host and other.entry_id != entry.entry_id
                for other in self._async_current_entries(include_ignore=False)
            ):
                errors[CONF_HOST] = "already_configured"
            if not errors:
                self._data = {**entry.data, CONF_HOST: host, CONF_PORT: port}
                return await self.async_step_reconfigure_credentials()

        port = entry.data.get(CONF_PORT, DEFAULT_PORT)
        current = entry.data[CONF_HOST] + (f":{port}" if port != DEFAULT_PORT else "")
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): TextSelector()}),
                user_input or {CONF_HOST: current},
            ),
            errors=errors,
            last_step=False,
        )

    async def async_step_reconfigure_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                **self._data,
                CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                # leeres Passwortfeld = bisheriges Passwort behalten
                CONF_PASSWORD: user_input.get(CONF_PASSWORD) or entry.data[CONF_PASSWORD],
            }
            if error := await self._try_login(data):
                errors["base"] = error
            else:
                host = data[CONF_HOST]
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=host,
                    title=f"Protect Sensor Bridge ({host})",
                    data=data,
                )
        return self.async_show_form(
            step_id="reconfigure_credentials",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USERNAME,
                        default=(user_input or {}).get(CONF_USERNAME, entry.data[CONF_USERNAME]),
                    ): TextSelector(),
                    vol.Optional(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"host": self._data[CONF_HOST]},
        )

    # ── Neu anmelden, wenn sich das Passwort geändert hat ────────────────────
    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_USERNAME: user_input[CONF_USERNAME].strip(),
                    CONF_PASSWORD: user_input[CONF_PASSWORD]}
            if error := await self._try_login(data):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): TextSelector(),
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ProtectConfigEntry) -> OptionsFlow:
        return ProtectSensorsOptionsFlow()


class ProtectSensorsOptionsFlow(OptionsFlow):
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            value = max(MIN_SCAN_INTERVAL, min(MAX_SCAN_INTERVAL, int(user_input[CONF_SCAN_INTERVAL])))
            return self.async_create_entry(data={CONF_SCAN_INTERVAL: value})
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_SCAN_INTERVAL, default=current): INTERVAL_SELECTOR}),
        )
