"""Konstanten für die Integration „Sensor Bridge für UniFi Protect“."""

from datetime import timedelta

DOMAIN = "protect_sensor_bridge"

CONF_VERIFY_SSL = "verify_ssl"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 443
DEFAULT_SCAN_INTERVAL = 5  # Sekunden
MIN_SCAN_INTERVAL = 5
MAX_SCAN_INTERVAL = 3600

# Private UniFi-OS-/Protect-API. Die öffentliche Integration API liefert z. B.
# das airQuality-Objekt des UP-AirQuality nicht aus, die private schon.
LOGIN_PATH = "/api/auth/login"
SENSORS_PATH = "/proxy/protect/api/sensors"

# Objekte im Sensor-JSON, die Messwerte der Form {"value": x, "status": "..."} enthalten
READING_GROUPS = ("stats", "airQuality")

# Reparatur-Hinweise
OFFLINE_ISSUE_AFTER = timedelta(minutes=30)
BATTERY_ISSUE_PERCENT = 10
ISSUE_TRACKER_URL = "https://github.com/noco242/ha-protect-sensor-bridge/issues"
