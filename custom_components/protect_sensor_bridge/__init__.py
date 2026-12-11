"""Protect Sensor Bridge (alle Typen inkl. UP-AirQuality) für Home Assistant."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import UniFiProtectClient
from .const import CONF_VERIFY_SSL, DEFAULT_PORT, DOMAIN
from .coordinator import ProtectSensorCoordinator, issue_ids_for_entry

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

type ProtectConfigEntry = ConfigEntry[ProtectSensorCoordinator]


def create_client(hass: HomeAssistant, data: Mapping[str, Any]) -> UniFiProtectClient:
    """Eigene Session mit 'unsafe' Cookie-Jar, damit Cookies auch bei IP-Adressen gespeichert werden."""
    verify_ssl = data.get(CONF_VERIFY_SSL, False)
    session = async_create_clientsession(
        hass, verify_ssl=verify_ssl, cookie_jar=aiohttp.CookieJar(unsafe=True)
    )
    return UniFiProtectClient(
        session,
        data[CONF_HOST],
        data[CONF_USERNAME],
        data[CONF_PASSWORD],
        port=data.get(CONF_PORT, DEFAULT_PORT),
        verify_ssl=verify_ssl,
    )


async def async_setup_entry(hass: HomeAssistant, entry: ProtectConfigEntry) -> bool:
    coordinator = ProtectSensorCoordinator(hass, entry, create_client(hass, dict(entry.data)))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ProtectConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _remove_issues(hass: HomeAssistant, entry: ProtectConfigEntry) -> None:
    for issue_id in issue_ids_for_entry(hass, entry.entry_id):
        ir.async_delete_issue(hass, DOMAIN, issue_id)


async def async_unload_entry(hass: HomeAssistant, entry: ProtectConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        _remove_issues(hass, entry)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ProtectConfigEntry) -> None:
    _remove_issues(hass, entry)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ProtectConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Löschen-Knopf am Gerät: nur erlaubt, wenn der Sensor nicht mehr in Protect ist."""
    current = entry.runtime_data.data or {}
    sensor_ids = [sid for (domain, sid) in device.identifiers if domain == DOMAIN]
    if any(sid in current for sid in sensor_ids):
        return False
    for sid in sensor_ids:
        ir.async_delete_issue(hass, DOMAIN, f"{entry.entry_id}_removed_{sid}")
    return True
