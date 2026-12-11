"""Messwert-Sensoren für alle UniFi-Protect-Sensoren.

Erkannt werden automatisch:
- jeder Messwert in den Objekten "stats" und "airQuality" ({"value": x, "status": "..."})
  -> Temperatur, Luftfeuchtigkeit, Licht, CO₂, VOC, Feinstaub, AQI, ...
- Batterie (batteryStatus.percentage)
- Signalstärke (bluetoothConnectionState.signalStrength), standardmäßig deaktiviert

Unbekannte Messwerte bekommen einen generischen Sensor, damit neue Geräte
von Ubiquiti ohne Code-Änderung zumindest Rohwerte liefern.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfTemperature,
)

# Ab HA 2026.x gibt es UnitOfDensity/UnitOfRatio; die alten CONCENTRATION_*-
# Konstanten sind veraltet und werden in 2027.8 entfernt. Für ältere HA-Versionen
# fallen wir auf die alten Konstanten zurück.
try:
    from homeassistant.const import UnitOfDensity, UnitOfRatio

    UG_PER_M3 = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
    PPM = UnitOfRatio.PARTS_PER_MILLION
except ImportError:  # ältere Home-Assistant-Versionen
    from homeassistant.const import (
        CONCENTRATION_MICROGRAMS_PER_CUBIC_METER as UG_PER_M3,
        CONCENTRATION_PARTS_PER_MILLION as PPM,
    )
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ProtectConfigEntry
from .const import READING_GROUPS
from .entity import ProtectSensorEntity, get_path

M = SensorStateClass.MEASUREMENT
UG = UG_PER_M3


def _d(key: str, name: str, **kw: Any) -> SensorEntityDescription:
    kw.setdefault("state_class", M)
    return SensorEntityDescription(key=key, name=name, **kw)


# Messwerte innerhalb von "stats" / "airQuality"
READINGS: dict[str, SensorEntityDescription] = {
    "temperature": _d("temperature", "Temperatur", device_class=SensorDeviceClass.TEMPERATURE,
                      native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    "humidity": _d("humidity", "Luftfeuchtigkeit", device_class=SensorDeviceClass.HUMIDITY,
                   native_unit_of_measurement=PERCENTAGE),
    "light": _d("light", "Helligkeit", device_class=SensorDeviceClass.ILLUMINANCE,
                native_unit_of_measurement=LIGHT_LUX),
    "aqi": _d("aqi", "Luftqualitätsindex", device_class=SensorDeviceClass.AQI),
    "co2": _d("co2", "CO₂", device_class=SensorDeviceClass.CO2,
              native_unit_of_measurement=PPM),
    "co": _d("co", "Kohlenmonoxid", device_class=SensorDeviceClass.CO,
             native_unit_of_measurement=PPM),
    "tvoc": _d("tvoc", "TVOC-Index", icon="mdi:molecule"),
    "voc": _d("voc", "VOC-Index", icon="mdi:molecule"),
    "nox": _d("nox", "NOx-Index", icon="mdi:smoke"),
    "vape": _d("vape", "Vape-Index", icon="mdi:smoking"),
    "pm1p0": _d("pm1p0", "Feinstaub PM1", device_class=SensorDeviceClass.PM1,
                native_unit_of_measurement=UG),
    "pm2p5": _d("pm2p5", "Feinstaub PM2.5", device_class=SensorDeviceClass.PM25,
                native_unit_of_measurement=UG),
    "pm4p0": _d("pm4p0", "Feinstaub PM4", icon="mdi:blur", native_unit_of_measurement=UG),
    "pm10p0": _d("pm10p0", "Feinstaub PM10", device_class=SensorDeviceClass.PM10,
                 native_unit_of_measurement=UG),
}

BATTERY = _d("battery", "Batterie", device_class=SensorDeviceClass.BATTERY,
             native_unit_of_measurement=PERCENTAGE, entity_category=EntityCategory.DIAGNOSTIC)
SIGNAL = _d("signal", "Signalstärke", device_class=SensorDeviceClass.SIGNAL_STRENGTH,
            native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
            entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False)

FIXED: list[tuple[tuple[str, ...], SensorEntityDescription]] = [
    (("batteryStatus", "percentage"), BATTERY),
    (("bluetoothConnectionState", "signalStrength"), SIGNAL),
]


def _reading_description(group: str, key: str) -> SensorEntityDescription:
    # Die unique_id entsteht aus dem JSON-Pfad, daher ist ein doppelter
    # Schlüssel (z. B. temperature in stats und airQuality) kein Problem.
    return READINGS.get(key) or _d(key, key, icon="mdi:gauge")


def _numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def discover(sensor: dict[str, Any]) -> list[tuple[tuple[str, ...], SensorEntityDescription]]:
    """Alle Messwerte eines Sensors finden, die gerade einen Zahlenwert haben."""
    found: list[tuple[tuple[str, ...], SensorEntityDescription]] = []
    for group in READING_GROUPS:
        obj = sensor.get(group)
        if not isinstance(obj, dict):
            continue
        for key, item in obj.items():
            value = item.get("value") if isinstance(item, dict) else item
            if _numeric(value):
                path = (group, key, "value") if isinstance(item, dict) else (group, key)
                found.append((path, _reading_description(group, key)))
    for path, desc in FIXED:
        if _numeric(get_path(sensor, path)):
            found.append((path, desc))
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
        new: list[ProtectValueSensor] = []
        for sensor_id, sensor in (coordinator.data or {}).items():
            for path, desc in discover(sensor):
                if (sensor_id, path) in known:
                    continue
                known.add((sensor_id, path))
                new.append(ProtectValueSensor(coordinator, sensor_id, desc, path))
        if new:
            async_add_entities(new)

    _add_new()
    # Neue Geräte oder Werte, die erst später eine Zahl liefern, kommen automatisch dazu
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class ProtectValueSensor(ProtectSensorEntity, SensorEntity):
    @property
    def native_value(self) -> float | None:
        value = self.raw_value
        return value if _numeric(value) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # Bei {"value": x, "status": "..."} den Status mitgeben (safe/neutral/high/...)
        if self._path[-1] == "value":
            status = get_path(self.device_data, (*self._path[:-1], "status"))
            if status is not None:
                return {"status": status}
        return None
