"""DataUpdateCoordinator: fragt die Konsole regelmäßig ab.

Zusätzlich pflegt er Hinweise unter Einstellungen → Reparaturen:
- Sensor ist länger offline
- Batterie eines Sensors ist fast leer
- Antwort der Konsole hat ein unerwartetes Format (Protect-Update?)
- Sensor wurde aus UniFi Protect entfernt (Gerät kann dann gelöscht werden)
Die Hinweise verschwinden von selbst, sobald das Problem behoben ist.

Neue Sensoren erscheinen automatisch; dazu gibt es eine Benachrichtigung mit
Link zum Gerät, damit man gleich einen Bereich zuweisen kann.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.components import persistent_notification
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import CannotConnect, InvalidAuth, UniFiProtectError, UniFiProtectClient
from .const import (
    BATTERY_ISSUE_PERCENT,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    ISSUE_TRACKER_URL,
    OFFLINE_ISSUE_AFTER,
)

_LOGGER = logging.getLogger(__name__)


def device_fields(sensor_id: str, sensor: dict[str, Any]) -> dict[str, Any]:
    """Geräteangaben eines Protect-Sensors als normales Wörterbuch."""
    mac = sensor.get("mac")
    return {
        "identifiers": {(DOMAIN, sensor_id)},
        "connections": {(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
        "name": sensor.get("name") or sensor.get("marketName") or "UniFi Protect Sensor",
        "manufacturer": "Ubiquiti",
        "model": sensor.get("marketName") or sensor.get("type"),
        "sw_version": sensor.get("firmwareVersion"),
    }


def device_info(sensor_id: str, sensor: dict[str, Any]) -> DeviceInfo:
    """Geräteinfo für die Entitäten."""
    fields = device_fields(sensor_id, sensor)
    return DeviceInfo(
        identifiers=fields["identifiers"],
        connections=fields["connections"],
        name=fields["name"],
        manufacturer=fields["manufacturer"],
        model=fields["model"],
        sw_version=fields["sw_version"],
    )


def issue_ids_for_entry(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Alle Reparatur-Hinweise, die zu einem Konfigurationseintrag gehören."""
    return [
        issue_id
        for (domain, issue_id) in ir.async_get(hass).issues
        if domain == DOMAIN and issue_id.startswith(f"{entry_id}_")
    ]


class ProtectSensorCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Hält die aktuellen Sensordaten: {sensor_id: sensor_json}."""

    config_entry: ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: UniFiProtectClient
    ) -> None:
        interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )
        self.client = client
        self.offline_since: dict[str, datetime] = {}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            data = await self.client.get_sensors()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="auth_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        except CannotConnect as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err
        except UniFiProtectError as err:
            # Konsole antwortet, aber nicht im erwarteten Format
            self._issue("api_changed", "api_changed", ir.IssueSeverity.ERROR, {"error": str(err)})
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="unexpected_response",
                translation_placeholders={"error": str(err)},
            ) from err
        self._clear("api_changed")
        self._handle_new_and_removed(data)
        self._update_device_issues(data)
        return data

    # ── Neue und entfernte Sensoren ─────────────────────────────────────────
    def _handle_new_and_removed(self, data: dict[str, dict[str, Any]]) -> None:
        reg = dr.async_get(self.hass)
        entry_id = self.config_entry.entry_id
        existing = {
            sid: device
            for device in dr.async_entries_for_config_entry(reg, entry_id)
            for (domain, sid) in device.identifiers
            if domain == DOMAIN
        }
        first_setup = not existing  # direkt nach dem Einrichten keine Benachrichtigungsflut

        for sensor_id, sensor in data.items():
            if sensor_id in existing:
                continue
            device = reg.async_get_or_create(config_entry_id=entry_id, **device_fields(sensor_id, sensor))
            if not first_setup:
                self._notify_new_sensor(sensor_id, sensor, device.id)

        if not data:
            return  # leere Antwort ist eher ein Aussetzer als "alles entfernt"
        for sensor_id, device in existing.items():
            if sensor_id in data:
                self._clear(f"removed_{sensor_id}")
            else:
                self._issue(
                    f"removed_{sensor_id}",
                    "sensor_removed",
                    ir.IssueSeverity.WARNING,
                    {
                        "name": device.name_by_user or device.name or sensor_id,
                        "url": f"/config/devices/device/{device.id}",
                    },
                )

    def _notify_new_sensor(self, sensor_id: str, sensor: dict[str, Any], device_id: str) -> None:
        name = sensor.get("name") or sensor.get("marketName") or sensor_id
        model = sensor.get("marketName") or sensor.get("type") or ""
        url = f"/config/devices/device/{device_id}"
        if (self.hass.config.language or "").startswith("de"):
            title = "Neuer UniFi-Protect-Sensor"
            message = (
                f"Der Sensor **{name}** ({model}) wurde in UniFi Protect hinzugefügt und "
                f"steht jetzt in Home Assistant zur Verfügung.\n\n"
                f"👉 [Zum Gerät]({url}), um einen Bereich zuzuweisen."
            )
        else:
            title = "New UniFi Protect sensor"
            message = (
                f"The sensor **{name}** ({model}) was added in UniFi Protect and is "
                f"now available in Home Assistant.\n\n"
                f"👉 [Open the device]({url}) to assign an area."
            )
        persistent_notification.async_create(
            self.hass, message, title=title, notification_id=f"{DOMAIN}_new_{sensor_id}"
        )

    # ── Reparatur-Hinweise ──────────────────────────────────────────────────
    def _issue_id(self, suffix: str) -> str:
        return f"{self.config_entry.entry_id}_{suffix}"

    def _issue(
        self,
        suffix: str,
        translation_key: str,
        severity: ir.IssueSeverity,
        placeholders: dict[str, str],
    ) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._issue_id(suffix),
            is_fixable=False,
            is_persistent=False,
            severity=severity,
            translation_key=translation_key,
            translation_placeholders=placeholders,
            learn_more_url=ISSUE_TRACKER_URL if translation_key == "api_changed" else None,
        )

    def _clear(self, suffix: str) -> None:
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id(suffix))

    def _update_device_issues(self, data: dict[str, dict[str, Any]]) -> None:
        now = dt_util.utcnow()
        for sensor_id, sensor in data.items():
            name = sensor.get("name") or sensor.get("marketName") or sensor_id

            # Offline
            if sensor.get("state") not in (None, "CONNECTED"):
                since = self.offline_since.setdefault(sensor_id, now)
                if now - since >= OFFLINE_ISSUE_AFTER:
                    self._issue(
                        f"offline_{sensor_id}",
                        "sensor_offline",
                        ir.IssueSeverity.WARNING,
                        {"name": name, "since": dt_util.as_local(since).strftime("%Y-%m-%d %H:%M")},
                    )
            else:
                self.offline_since.pop(sensor_id, None)
                self._clear(f"offline_{sensor_id}")

            # Batterie
            battery = sensor.get("batteryStatus")
            if isinstance(battery, dict):
                percent = battery.get("percentage")
                low = battery.get("isLow") is True or (
                    isinstance(percent, (int, float)) and percent <= BATTERY_ISSUE_PERCENT
                )
                if low:
                    self._issue(
                        f"battery_{sensor_id}",
                        "battery_low",
                        ir.IssueSeverity.WARNING,
                        {"name": name, "percent": "?" if percent is None else str(percent)},
                    )
                else:
                    self._clear(f"battery_{sensor_id}")

        # Sensoren, die aus Protect entfernt wurden: ihre Hinweise aufräumen
        known = {f"{prefix}_{sid}" for sid in data for prefix in ("offline", "battery")}
        for issue_id in issue_ids_for_entry(self.hass, self.config_entry.entry_id):
            suffix = issue_id.removeprefix(f"{self.config_entry.entry_id}_")
            if suffix.startswith(("offline_", "battery_")) and suffix not in known:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                self.offline_since.pop(suffix.split("_", 1)[1], None)
