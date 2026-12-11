"""Gemeinsame Basis: Gerätezuordnung und Zugriff auf verschachtelte JSON-Felder."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ProtectSensorCoordinator, device_info


def get_path(data: dict[str, Any] | None, path: tuple[str, ...]) -> Any:
    """Liest z. B. ('batteryStatus', 'percentage') aus dem Sensor-JSON."""
    cur: Any = data
    for part in path:
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def has_path(data: dict[str, Any] | None, path: tuple[str, ...]) -> bool:
    cur: Any = data
    for part in path:
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


class ProtectSensorEntity(CoordinatorEntity[ProtectSensorCoordinator]):
    """Eine Entität gehört immer zu genau einem Protect-Sensor (Gerät)."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ProtectSensorCoordinator,
        sensor_id: str,
        description: EntityDescription,
        path: tuple[str, ...],
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._sensor_id = sensor_id
        self._path = path
        self._attr_unique_id = f"{sensor_id}_{'_'.join(path)}"
        self._attr_device_info = device_info(sensor_id, coordinator.data[sensor_id])

    @property
    def device_data(self) -> dict[str, Any] | None:
        return (self.coordinator.data or {}).get(self._sensor_id)

    @property
    def raw_value(self) -> Any:
        return get_path(self.device_data, self._path)

    @property
    def available(self) -> bool:
        dev = self.device_data
        if not super().available or dev is None:
            return False
        if dev.get("state") not in (None, "CONNECTED"):
            return False
        return has_path(dev, self._path)
