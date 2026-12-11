"""Diagnosedaten (Integration -> Diagnose herunterladen). Zeigt alle Rohfelder der Sensoren."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from . import ProtectConfigEntry

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME, "mac", "host", "ip", "bluetoothConnectionState", "bridge", "camera"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ProtectConfigEntry
) -> dict[str, Any]:
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "sensors": async_redact_data(entry.runtime_data.data or {}, TO_REDACT),
    }
