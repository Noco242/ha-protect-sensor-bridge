"""DataUpdateCoordinator: fragt die Konsole regelmäßig ab.

Zusätzlich pflegt er Hinweise unter Einstellungen → Reparaturen:
- Sensor ist länger offline
- Batterie eines Sensors ist fast leer
- Antwort der Konsole hat ein unerwartetes Format (Protect-Update?)
Die Hinweise verschwinden von selbst, sobald das Problem behoben ist.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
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


def issue_ids_for_entry(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Alle Reparatur-Hinweise, die zu einem Konfigurationseintrag gehören."""
    return [
        issue_id
        for (domain, issue_id) in ir.async_get(hass).issues
        if domain == DOMAIN and issue_id.startswith(f"{entry_id}_")
    ]


class ProtectSensorCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Hält die aktuellen Sensordaten: {sensor_id: sensor_json}."""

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
            raise ConfigEntryAuthFailed(str(err)) from err
        except CannotConnect as err:
            raise UpdateFailed(str(err)) from err
        except UniFiProtectError as err:
            # Konsole antwortet, aber nicht im erwarteten Format
            self._issue("api_changed", "api_changed", ir.IssueSeverity.ERROR, {"error": str(err)})
            raise UpdateFailed(str(err)) from err
        self._clear("api_changed")
        self._update_device_issues(data)
        return data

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
