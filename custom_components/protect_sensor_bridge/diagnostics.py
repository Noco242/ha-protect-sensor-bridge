"""Diagnose-Download (Integration → ⋮ → Diagnose herunterladen).

Enthält alles, was man zur Fehlersuche braucht, aber nie Zugangsdaten:
- Version der Integration und Zustand der letzten Abfrage
- offene Reparatur-Hinweise
- pro Sensor: die Rohdaten aus UniFi Protect und welche Entitäten daraus wurden

Ausgeblendet werden Benutzername, Passwort, Adresse der Konsole und MAC-Adressen,
auch wenn sie in Fehlermeldungen vorkommen.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.loader import async_get_integration

from . import ProtectConfigEntry
from .const import DOMAIN
from .coordinator import issue_ids_for_entry

TO_REDACT = {
    CONF_PASSWORD,
    CONF_USERNAME,
    CONF_HOST,
    "mac",
    "ip",
    "ipAddress",
    "bridge",
    "camera",
}


def _scrub(text: str, secrets: list[str]) -> str:
    """Entfernt Adresse/Benutzername aus freiem Text (z. B. Fehlermeldungen)."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, REDACTED)
    return text


def _secrets(entry: ProtectConfigEntry) -> list[str]:
    return [str(entry.data.get(CONF_HOST, "")), str(entry.data.get(CONF_USERNAME, ""))]


def _sensor_ids(device: dr.DeviceEntry) -> list[str]:
    return [sid for (domain, sid) in device.identifiers if domain == DOMAIN]


def _entities_for(hass: HomeAssistant, entry: ProtectConfigEntry, sensor_id: str) -> list[dict[str, Any]]:
    """Welche Entitäten aus einem Sensor entstanden sind (ohne persönliche Namen)."""
    registry = er.async_get(hass)
    result = []
    for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
        if not ent.unique_id.startswith(f"{sensor_id}_"):
            continue
        state = hass.states.get(ent.entity_id)
        result.append(
            {
                "field": ent.unique_id.removeprefix(f"{sensor_id}_"),
                "platform": ent.domain,
                "disabled": ent.disabled_by is not None,
                "state": state.state if state else None,
            }
        )
    return sorted(result, key=lambda e: e["field"])


def _issues(hass: HomeAssistant, entry: ProtectConfigEntry, secrets: list[str]) -> list[dict[str, Any]]:
    registry = ir.async_get(hass)
    result = []
    for issue_id in issue_ids_for_entry(hass, entry.entry_id):
        issue = registry.async_get_issue(DOMAIN, issue_id)
        if issue is None:  # pragma: no cover - nur bei gleichzeitigem Löschen
            continue
        result.append(
            {
                "type": issue.translation_key,
                "severity": str(issue.severity),
                "details": {
                    key: _scrub(str(value), secrets)
                    for key, value in (issue.translation_placeholders or {}).items()
                    if key != "url"
                },
            }
        )
    return result


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ProtectConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    secrets = _secrets(entry)
    integration = await async_get_integration(hass, DOMAIN)
    last_error = coordinator.last_exception
    sensors = coordinator.data or {}
    return {
        "integration_version": str(integration.version),
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "status": {
            "last_update_success": coordinator.last_update_success,
            "update_interval_seconds": (
                coordinator.update_interval.total_seconds() if coordinator.update_interval else None
            ),
            "last_error": _scrub(f"{type(last_error).__name__}: {last_error}", secrets)
            if last_error
            else None,
            "sensor_count": len(sensors),
        },
        "repair_issues": _issues(hass, entry, secrets),
        "sensors": {
            sensor_id: {
                "raw": async_redact_data(sensor, TO_REDACT),
                "entities": _entities_for(hass, entry, sensor_id),
            }
            for sensor_id, sensor in sensors.items()
        },
    }


async def async_get_device_diagnostics(
    hass: HomeAssistant, entry: ProtectConfigEntry, device: dr.DeviceEntry
) -> dict[str, Any]:
    """Diagnose für ein einzelnes Gerät (Gerät → ⋮ → Diagnose herunterladen)."""
    sensors = entry.runtime_data.data or {}
    integration = await async_get_integration(hass, DOMAIN)
    result: dict[str, Any] = {"integration_version": str(integration.version), "sensors": {}}
    for sensor_id in _sensor_ids(device):
        sensor = sensors.get(sensor_id)
        result["sensors"][sensor_id] = {
            "in_unifi_protect": sensor is not None,
            "raw": async_redact_data(sensor, TO_REDACT) if sensor else None,
            "entities": _entities_for(hass, entry, sensor_id),
        }
    return result
