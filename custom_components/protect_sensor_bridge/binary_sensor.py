"""Binärsensoren: Tür/Fenster offen, Bewegung, Wasser, Rauch, Glasbruch, Sabotage, ...

Bekannte Felder haben feste Gerätetypen. Zusätzlich wird jedes Feld auf
oberster Ebene, das auf "DetectedAt" oder "TriggeredAt" endet, automatisch als
Erkennung angelegt (an = Zeitstempel gesetzt, aus = null). So werden auch
Felder neuer Sensoren (z. B. Glasbruch, Rauch/CO) mitgenommen.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)

try:  # Home Assistant 2026.x
    from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
except ImportError:  # pragma: no cover - ältere Home-Assistant-Versionen
    from homeassistant.components.binary_sensor import BinarySensorDeviceClass  # type: ignore[attr-defined, unused-ignore]
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ProtectConfigEntry
from .coordinator import ProtectSensorCoordinator
from .entity import ProtectSensorEntity, has_path

# Alle Werte kommen aus einer gemeinsamen Abfrage -> keine Begrenzung nötig
PARALLEL_UPDATES = 0

D = BinarySensorDeviceClass


def _b(key: str, **kw: Any) -> BinarySensorEntityDescription:
    """Name kommt aus translations/<sprache>.json (entity.binary_sensor.<key>.name)."""
    kw.setdefault("translation_key", key)
    return BinarySensorEntityDescription(key=key, **kw)


# Echte Wahr/Falsch-Felder
BOOL_FIELDS: dict[tuple[str, ...], BinarySensorEntityDescription] = {
    ("isOpened",): _b("opening", device_class=D.OPENING),
    ("isMotionDetected",): _b("motion", device_class=D.MOTION),
    ("batteryStatus", "isLow"): _b("battery_low", device_class=D.BATTERY,
                                   entity_category=EntityCategory.DIAGNOSTIC),
}

# Zeitstempel-Felder: gesetzt = aktiv
TIMESTAMP_FIELDS: dict[str, BinarySensorEntityDescription] = {
    "leakDetectedAt": _b("leak", device_class=D.MOISTURE),
    "externalLeakDetectedAt": _b("external_leak", device_class=D.MOISTURE),
    "tamperingDetectedAt": _b("tamper", device_class=D.TAMPER),
    "alarmTriggeredAt": _b("alarm", device_class=D.SAFETY),
    "smokeDetectedAt": _b("smoke", device_class=D.SMOKE),
    "coDetectedAt": _b("co", device_class=D.CO),
    "glassBreakDetectedAt": _b("glass_break", device_class=D.SAFETY),
    "vapeDetectedAt": _b("vape", device_class=D.SAFETY),
}

AUTO_TS = re.compile(r".+(DetectedAt|TriggeredAt)$")
IGNORED_TS = {"motionDetectedAt"}  # Bewegung gibt es schon als isMotionDetected


def _humanize(field: str) -> str:
    base = re.sub(r"(DetectedAt|TriggeredAt)$", "", field)
    return re.sub(r"(?<!^)([A-Z])", r" \1", base).capitalize() or field


def discover(sensor: dict[str, Any]) -> list[tuple[tuple[str, ...], BinarySensorEntityDescription, bool]]:
    """Liefert (Pfad, Beschreibung, ist_zeitstempel)."""
    found = []
    for path, desc in BOOL_FIELDS.items():
        if has_path(sensor, path):
            found.append((path, desc, False))
    for field in sensor:
        if field in IGNORED_TS:
            continue
        if field in TIMESTAMP_FIELDS:
            found.append(((field,), TIMESTAMP_FIELDS[field], True))
        elif AUTO_TS.match(field):
            found.append(((field,), BinarySensorEntityDescription(
                key=field, name=_humanize(field), device_class=D.PROBLEM), True))
    return found


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ProtectConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[tuple[str, tuple[str, ...]]] = set()

    @callback
    def _add_new() -> None:
        new: list[ProtectBinarySensor] = []
        for sensor_id, sensor in (coordinator.data or {}).items():
            for path, desc, is_ts in discover(sensor):
                if (sensor_id, path) in known:
                    continue
                known.add((sensor_id, path))
                new.append(ProtectBinarySensor(coordinator, sensor_id, desc, path, is_ts))
        if new:
            async_add_entities(new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class ProtectBinarySensor(ProtectSensorEntity, BinarySensorEntity):
    def __init__(
        self,
        coordinator: ProtectSensorCoordinator,
        sensor_id: str,
        description: BinarySensorEntityDescription,
        path: tuple[str, ...],
        is_timestamp: bool,
    ) -> None:
        super().__init__(coordinator, sensor_id, description, path)
        self._is_timestamp = is_timestamp

    @property
    def is_on(self) -> bool | None:
        value = self.raw_value
        if self._is_timestamp:
            return value is not None
        return bool(value) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        value = self.raw_value
        if self._is_timestamp and isinstance(value, (int, float)):
            # Protect liefert Millisekunden seit 1970
            return {"since": datetime.fromtimestamp(value / 1000, tz=UTC).isoformat()}
        return None
