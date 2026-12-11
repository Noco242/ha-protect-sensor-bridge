"""DataUpdateCoordinator: fragt die Konsole regelmäßig ab."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import InvalidAuth, UniFiProtectError, UniFiProtectClient
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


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

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            return await self.client.get_sensors()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except UniFiProtectError as err:
            raise UpdateFailed(str(err)) from err
