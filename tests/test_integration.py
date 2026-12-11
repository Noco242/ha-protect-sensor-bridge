"""Ende-zu-Ende-Test mit Beispieldaten aller Sensortypen (API gemockt)."""
import copy
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.protect_sensor_bridge.const import DOMAIN

NULL = {"value": None, "status": "unknown"}
SENSORS = {
    "aq1": {"id": "aq1", "name": "Büro Luft", "marketName": "UP-AirQuality", "state": "CONNECTED",
            "mac": "AA", "stats": {"temperature": NULL, "humidity": NULL, "light": NULL},
            "airQuality": {"aqi": {"value": 42, "status": "safe"}, "co2": {"value": 612, "status": "safe"},
                           "tvoc": {"value": 100, "status": "neutral"}, "voc": {"value": 98, "status": "neutral"},
                           "vape": {"value": 0, "status": "safe"}, "pm2p5": {"value": 3.1, "status": "safe"},
                           "pm1p0": {"value": 2, "status": "safe"}, "pm4p0": {"value": 3.5, "status": "safe"},
                           "pm10p0": {"value": 4, "status": "safe"}, "temperature": {"value": 21.4, "status": "neutral"},
                           "humidity": {"value": 45, "status": "neutral"}, "newThing": {"value": 7, "status": "safe"}}},
    "door": {"id": "door", "name": "Haustür", "marketName": "USL-Entry", "state": "CONNECTED",
             "isOpened": True, "batteryStatus": {"percentage": 88, "isLow": False},
             "stats": {"temperature": NULL}, "tamperingDetectedAt": None, "openStatusChangedAt": 1},
    "env": {"id": "env", "name": "Keller", "marketName": "USL-Environmental", "state": "CONNECTED",
            "stats": {"temperature": {"value": 12.5, "status": "neutral"},
                      "humidity": {"value": 70, "status": "high"}, "light": {"value": 3, "status": "neutral"}},
            "leakDetectedAt": 1765440000000, "batteryStatus": {"percentage": 100, "isLow": False}},
    "smoke": {"id": "smoke", "name": "Flur Rauchmelder", "marketName": "USL-SmokeCO", "state": "CONNECTED",
              "smokeDetectedAt": None, "coDetectedAt": None, "batteryStatus": {"percentage": 5, "isLow": True}},
    "pir": {"id": "pir", "name": "Garage", "marketName": "USL-Motion", "state": "DISCONNECTED",
            "isMotionDetected": False, "motionDetectedAt": 123, "glassBreakDetectedAt": None,
            "batteryStatus": {"percentage": 60, "isLow": False}},
}
DATA = {"host": "192.168.1.1", "username": "ha", "password": "x", "port": 443, "verify_ssl": False}
GET = "custom_components.protect_sensor_bridge.api.UniFiProtectClient.get_sensors"


async def _setup(hass, data):
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="192.168.1.1")
    entry.add_to_hass(hass)
    with patch(GET, return_value=data):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _device(hass, entry, sensor_id):
    """Gerät eines Sensors (funktioniert mit alten und neuen HA-Versionen)."""
    from homeassistant.helpers import device_registry as dr
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        if (DOMAIN, sensor_id) in device.identifiers:
            return device
    return None


def _eid(hass, sensor_id, path, platform):
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{sensor_id}_{path}")


async def test_all_sensor_types(hass: HomeAssistant) -> None:
    await _setup(hass, copy.deepcopy(SENSORS))
    st = lambda sid, path, p="sensor": hass.states.get(_eid(hass, sid, path, p))

    # Luftqualität
    assert st("aq1", "airQuality_co2_value").state == "612"
    assert st("aq1", "airQuality_co2_value").attributes["unit_of_measurement"] == "ppm"
    assert st("aq1", "airQuality_co2_value").attributes["status"] == "safe"
    assert st("aq1", "airQuality_pm2p5_value").attributes["device_class"] == "pm25"
    assert st("aq1", "airQuality_temperature_value").state == "21.4"
    assert st("aq1", "airQuality_newThing_value").state == "7"          # unbekanntes Feld
    assert _eid(hass, "aq1", "stats_temperature_value", "sensor") is None  # null -> keine Leiche
    # Tür
    assert st("door", "isOpened", "binary_sensor").state == "on"
    assert st("door", "isOpened", "binary_sensor").attributes["device_class"] == "opening"
    assert st("door", "tamperingDetectedAt", "binary_sensor").state == "off"
    assert st("door", "batteryStatus_percentage").state == "88"
    # Umwelt / Wasser
    assert st("env", "stats_temperature_value").state == "12.5"
    assert st("env", "stats_light_value").attributes["unit_of_measurement"] == "lx"
    leak = st("env", "leakDetectedAt", "binary_sensor")
    assert leak.state == "on" and leak.attributes["device_class"] == "moisture" and "since" in leak.attributes
    # Rauch/CO
    assert st("smoke", "smokeDetectedAt", "binary_sensor").attributes["device_class"] == "smoke"
    assert st("smoke", "coDetectedAt", "binary_sensor").state == "off"
    assert st("smoke", "batteryStatus_isLow", "binary_sensor").state == "on"
    # Getrennter Sensor -> nicht verfügbar, motionDetectedAt ignoriert
    assert st("pir", "isMotionDetected", "binary_sensor").state == "unavailable"
    assert st("pir", "glassBreakDetectedAt", "binary_sensor") is not None
    assert _eid(hass, "pir", "motionDetectedAt", "binary_sensor") is None

    # Geräte angelegt
    from homeassistant.helpers import device_registry as dr
    assert len(dr.async_entries_for_config_entry(dr.async_get(hass), hass.config_entries.async_entries(DOMAIN)[0].entry_id)) == 5


async def test_update_and_new_values(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    data = copy.deepcopy(SENSORS)
    data["aq1"]["airQuality"]["co2"]["value"] = 1500
    data["door"]["isOpened"] = False
    data["door"]["stats"]["temperature"] = {"value": 19, "status": "neutral"}   # wird erst jetzt gemeldet
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert hass.states.get(_eid(hass, "aq1", "airQuality_co2_value", "sensor")).state == "1500"
    assert hass.states.get(_eid(hass, "door", "isOpened", "binary_sensor")).state == "off"
    assert hass.states.get(_eid(hass, "door", "stats_temperature_value", "sensor")).state == "19"


REACH = "custom_components.protect_sensor_bridge.config_flow.check_reachable"


async def test_config_flow(hass: HomeAssistant) -> None:
    from custom_components.protect_sensor_bridge import api
    from custom_components.protect_sensor_bridge.config_flow import parse_host

    # Adress-Bereinigung
    assert parse_host(" https://192.168.1.1/protect/dashboard ") == ("192.168.1.1", 443)
    assert parse_host("192.168.1.1:8443") == ("192.168.1.1", 8443)
    assert parse_host("UNIFI.local") == ("unifi.local", 443)
    assert parse_host("") is None and parse_host("ab cd") is None

    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["step_id"] == "user"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["step_id"] == "console"
    fid = r["flow_id"]

    r = await hass.config_entries.flow.async_configure(fid, {"host": "unifi.ui.com"})
    assert r["errors"] == {"host": "cloud_address"}
    with patch(REACH, side_effect=api.CannotConnect("x")):
        r = await hass.config_entries.flow.async_configure(fid, {"host": "192.168.1.1"})
    assert r["errors"] == {"host": "cannot_connect"}
    with patch(REACH, return_value=None):
        r = await hass.config_entries.flow.async_configure(fid, {"host": "https://192.168.1.1/protect"})
    assert r["step_id"] == "credentials"

    for exc, key in ((api.InvalidAuth("x"), "invalid_auth"), (api.TwoFactorRequired("x"), "two_factor"),
                     (api.NoPermission("x"), "no_permission"), (api.NotUniFiOS("x"), "not_unifi_os"),
                     (api.ProtectNotFound("x"), "protect_not_found"), (RuntimeError("x"), "unknown")):
        with patch(GET, side_effect=exc):
            r = await hass.config_entries.flow.async_configure(fid, {"username": "ha", "password": "x"})
        assert r["errors"] == {"base": key}, key

    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        r = await hass.config_entries.flow.async_configure(fid, {"username": " ha ", "password": "x"})
    assert r["step_id"] == "finish"
    assert r["description_placeholders"]["count"] == "5"
    assert "Büro Luft" in r["description_placeholders"]["sensor_list"]

    with patch("custom_components.protect_sensor_bridge.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(fid, {"scan_interval": 5})
    assert r["type"] == "create_entry" and r["title"] == "Protect Sensor Bridge (192.168.1.1)"
    assert r["data"] == {"host": "192.168.1.1", "port": 443, "username": "ha", "password": "x", "verify_ssl": False}
    assert r["options"] == {"scan_interval": 5}

    # Gleiche Konsole ein zweites Mal -> Abbruch
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "192.168.1.1"})
    assert r["type"] == "abort" and r["reason"] == "already_configured"


async def test_config_flow_no_sensors(hass: HomeAssistant) -> None:
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    with patch(REACH, return_value=None):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "10.0.0.2"})
    with patch(GET, return_value={}):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "ha", "password": "x"})
    assert r["step_id"] == "finish_empty"
    with patch("custom_components.protect_sensor_bridge.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"scan_interval": 30})
    assert r["type"] == "create_entry"


async def test_auth_failure_starts_reauth(hass: HomeAssistant) -> None:
    from custom_components.protect_sensor_bridge.api import InvalidAuth
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="192.168.1.1")
    entry.add_to_hass(hass)
    with patch(GET, side_effect=InvalidAuth("x")):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_entity_names_translated(hass: HomeAssistant) -> None:
    await _setup(hass, copy.deepcopy(SENSORS))
    name = lambda sid, path, p="sensor": hass.states.get(_eid(hass, sid, path, p)).attributes["friendly_name"]
    assert name("aq1", "airQuality_pm2p5_value") == "Büro Luft PM2.5"
    assert name("aq1", "airQuality_aqi_value") == "Büro Luft Air quality index"
    assert name("aq1", "airQuality_newThing_value") == "Büro Luft newThing"   # unbekannt: Rohname
    assert name("door", "isOpened", "binary_sensor") == "Haustür Contact"
    assert name("env", "leakDetectedAt", "binary_sensor") == "Keller Leak"


async def test_repairs(hass: HomeAssistant) -> None:
    from datetime import timedelta
    from homeassistant.helpers import issue_registry as ir
    from homeassistant.util import dt as dt_util

    entry = await _setup(hass, copy.deepcopy(SENSORS))
    coord = entry.runtime_data
    reg = ir.async_get(hass)
    iid = lambda s: f"{entry.entry_id}_{s}"

    # Rauchmelder meldet isLow -> Batterie-Hinweis
    issue = reg.async_get_issue(DOMAIN, iid("battery_smoke"))
    assert issue is not None and issue.translation_placeholders == {"name": "Flur Rauchmelder", "percent": "5"}
    # Garage ist offline, aber noch keine 30 Minuten -> noch kein Hinweis
    assert reg.async_get_issue(DOMAIN, iid("offline_pir")) is None
    coord.offline_since["pir"] = dt_util.utcnow() - timedelta(minutes=31)
    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        await coord.async_refresh()
    assert reg.async_get_issue(DOMAIN, iid("offline_pir")).translation_key == "sensor_offline"

    # Batterie getauscht, Sensor wieder online -> Hinweise verschwinden
    data = copy.deepcopy(SENSORS)
    data["smoke"]["batteryStatus"] = {"percentage": 100, "isLow": False}
    data["pir"]["state"] = "CONNECTED"
    with patch(GET, return_value=data):
        await coord.async_refresh()
    assert reg.async_get_issue(DOMAIN, iid("battery_smoke")) is None
    assert reg.async_get_issue(DOMAIN, iid("offline_pir")) is None

    # Unerwartetes Format -> Hinweis, danach wieder weg
    from custom_components.protect_sensor_bridge.api import UniFiProtectError
    with patch(GET, side_effect=UniFiProtectError("Unerwartete Antwort")):
        await coord.async_refresh()
    assert reg.async_get_issue(DOMAIN, iid("api_changed")).severity == ir.IssueSeverity.ERROR
    with patch(GET, return_value=data):
        await coord.async_refresh()
    assert reg.async_get_issue(DOMAIN, iid("api_changed")) is None

    # Entfernen räumt alle Hinweise auf
    data["smoke"]["batteryStatus"]["isLow"] = True
    with patch(GET, return_value=data):
        await coord.async_refresh()
    assert reg.async_get_issue(DOMAIN, iid("battery_smoke")) is not None
    await hass.config_entries.async_remove(entry.entry_id)
    assert not [i for (d, i) in reg.issues if d == DOMAIN]


async def test_reconfigure(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    other = MockConfigEntry(domain=DOMAIN, data={**DATA, "host": "10.0.0.9"}, unique_id="10.0.0.9")
    other.add_to_hass(hass)

    r = await entry.start_reconfigure_flow(hass)
    assert r["step_id"] == "reconfigure"
    fid = r["flow_id"]
    with patch(REACH, return_value=None):
        r = await hass.config_entries.flow.async_configure(fid, {"host": "10.0.0.9"})
    assert r["errors"] == {"host": "already_configured"}
    with patch(REACH, return_value=None):
        r = await hass.config_entries.flow.async_configure(fid, {"host": "https://192.168.5.1:8443/"})
    assert r["step_id"] == "reconfigure_credentials"
    from custom_components.protect_sensor_bridge.api import InvalidAuth
    with patch(GET, side_effect=InvalidAuth("x")):
        r = await hass.config_entries.flow.async_configure(fid, {"username": "ha"})
    assert r["errors"] == {"base": "invalid_auth"}
    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        r = await hass.config_entries.flow.async_configure(fid, {"username": "neu"})
        await hass.async_block_till_done()
    assert r["type"] == "abort" and r["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "192.168.5.1" and entry.data["port"] == 8443
    assert entry.data["username"] == "neu" and entry.data["password"] == "x"   # altes Passwort behalten
    assert entry.unique_id == "192.168.5.1"
    assert entry.title == "Protect Sensor Bridge (192.168.5.1)"
    # Entitäten bleiben dieselben
    assert _eid(hass, "aq1", "airQuality_co2_value", "sensor") == "sensor.buro_luft_co2"


# ── v0.5.0 ──────────────────────────────────────────────────────────────────
PROBE = "custom_components.protect_sensor_bridge.config_flow.probe_protect"


async def test_air_quality_rating(hass: HomeAssistant) -> None:
    from custom_components.protect_sensor_bridge.sensor import air_quality_rating

    assert air_quality_rating({"co2": {"value": 500, "status": "safe"}}) == ("good", "co2")
    assert air_quality_rating({"co2": {"value": 900, "status": "neutral"},
                               "pm2p5": {"value": 3, "status": "safe"}}) == ("moderate", "co2")
    assert air_quality_rating({"co2": {"value": 900, "status": "neutral"},
                               "pm2p5": {"value": 80, "status": "high"}}) == ("poor", "pm2p5")
    # Temperatur/Feuchte zählen nicht, unbekannte Status werden ignoriert
    assert air_quality_rating({"humidity": {"value": 80, "status": "high"},
                               "co2": {"value": 1, "status": "komisch"}}) == (None, None)

    entry = await _setup(hass, copy.deepcopy(SENSORS))
    eid = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "aq1_airQuality_rating")
    st = hass.states.get(eid)
    assert st.state == "moderate" and st.attributes["options"] == ["good", "moderate", "poor"]  # VOC neutral
    assert st.attributes["friendly_name"] == "Büro Luft Air quality"
    # Kein Ampel-Sensor für Geräte ohne airQuality
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "door_airQuality_rating") is None
    data = copy.deepcopy(SENSORS)
    data["aq1"]["airQuality"]["co2"] = {"value": 2100, "status": "high"}
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    st = hass.states.get(eid)
    assert st.state == "poor" and st.attributes["cause"] == "co2"


async def test_discovery_dhcp(hass: HomeAssistant) -> None:
    try:
        from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
    except ImportError:
        from homeassistant.components.dhcp import DhcpServiceInfo
    info = DhcpServiceInfo(ip="192.168.1.1", hostname="udm", macaddress="e063da000000")

    # Access Point o. Ä. -> stiller Abbruch
    with patch(PROBE, return_value=False):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    assert r["type"] == "abort" and r["reason"] == "not_unifi_os"

    with patch(PROBE, return_value=True):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    assert r["step_id"] == "discovery_confirm"
    assert r["description_placeholders"] == {"host": "192.168.1.1"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["step_id"] == "credentials"
    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "ha", "password": "x"})
    with patch("custom_components.protect_sensor_bridge.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"scan_interval": 5})
    assert r["type"] == "create_entry" and r["data"]["host"] == "192.168.1.1"

    # Schon eingerichtet -> nicht noch einmal melden
    with patch(PROBE, return_value=True):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    assert r["type"] == "abort" and r["reason"] == "already_configured"


async def test_prefill_from_official_integration(hass: HomeAssistant) -> None:
    MockConfigEntry(domain="unifiprotect", data={"host": "10.1.1.1"}).add_to_hass(hass)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["step_id"] == "console"
    key = next(k for k in r["data_schema"].schema if k == "host")
    assert key.description == {"suggested_value": "10.1.1.1"}


async def test_new_and_removed_sensors(hass: HomeAssistant) -> None:
    from homeassistant.helpers import issue_registry as ir

    hass.config.language = "de"
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    from homeassistant.components import persistent_notification as pn
    ids = lambda: set(pn._async_get_or_create_notifications(hass))  # noqa: SLF001
    assert not any(i.startswith(f"{DOMAIN}_new_") for i in ids())   # Ersteinrichtung: keine Flut

    # Neuer Sensor kommt dazu
    data = copy.deepcopy(SENSORS)
    data["kitchen"] = {"id": "kitchen", "name": "Küche", "marketName": "USL-Entry", "state": "CONNECTED",
                       "isOpened": False, "batteryStatus": {"percentage": 100, "isLow": False}}
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert f"{DOMAIN}_new_kitchen" in ids()
    note = pn._async_get_or_create_notifications(hass)[f"{DOMAIN}_new_kitchen"]  # noqa: SLF001
    assert note["title"] == "Neuer UniFi-Protect-Sensor"
    kitchen = _device(hass, entry, "kitchen")
    assert f"/config/devices/device/{kitchen.id}" in note["message"] and "Küche" in note["message"]
    assert hass.states.get(_eid(hass, "kitchen", "isOpened", "binary_sensor")).state == "off"

    # Sensor verschwindet aus Protect -> Hinweis, Löschen erlaubt
    from custom_components.protect_sensor_bridge import async_remove_config_entry_device
    del data["door"]
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    issues = ir.async_get(hass)
    issue = issues.async_get_issue(DOMAIN, f"{entry.entry_id}_removed_door")
    door = _device(hass, entry, "door")
    assert issue.translation_placeholders == {"name": "Haustür", "url": f"/config/devices/device/{door.id}"}
    assert await async_remove_config_entry_device(hass, entry, door) is True
    assert issues.async_get_issue(DOMAIN, f"{entry.entry_id}_removed_door") is None
    # Vorhandene Sensoren dürfen nicht gelöscht werden
    assert await async_remove_config_entry_device(hass, entry, kitchen) is False

    # Leere Antwort (Aussetzer) meldet nicht alles als entfernt
    with patch(GET, return_value={}):
        await entry.runtime_data.async_refresh()
    assert issues.async_get_issue(DOMAIN, f"{entry.entry_id}_removed_kitchen") is None


async def test_blueprints_valid(hass: HomeAssistant) -> None:
    import pathlib
    from homeassistant.components.blueprint import models
    from homeassistant.components.automation.config import (
        AUTOMATION_BLUEPRINT_SCHEMA,
        async_validate_config_item,
    )
    from homeassistant.components.blueprint.models import BlueprintInputs
    from homeassistant.components.device_automation import action as device_action

    sent_to_phone: list[dict] = []

    async def _phone_action(hass: HomeAssistant, config: dict) -> dict:
        # Die Handy-Komponente braucht Zusatzpakete, die es hier nicht gibt.
        # Darum nur prüfen, dass jede Handy-Aktion eine Nachricht hat.
        assert config["domain"] == "mobile_app" and config["type"] == "notify"
        assert "message" in config
        sent_to_phone.append(config)
        return config
    from homeassistant.util.yaml import load_yaml_dict

    folder = pathlib.Path(__file__).parent.parent / "blueprints/automation/protect_sensor_bridge"
    files = sorted(folder.glob("*.yaml"))
    assert len(files) == 4
    for f in files:
        bp = models.Blueprint(load_yaml_dict(str(f)), expected_domain="automation",
                              schema=AUTOMATION_BLUEPRINT_SCHEMA)
        assert bp.metadata["source_url"].endswith(f.name)
        # Mit Beispielwerten befüllen und als fertige Automation prüfen
        # (findet z. B. Vorlagen an Stellen, an denen Home Assistant keine erlaubt)
        inputs = {}
        for key, spec in bp.inputs.items():
            if "default" in spec:
                continue
            sel = spec["selector"]
            if "entity" in sel:
                domain = sel["entity"]["filter"][0]["domain"]
                domain = domain[0] if isinstance(domain, list) else domain
                inputs[key] = [f"{domain}.beispiel"]
            elif "device" in sel:
                inputs[key] = "0123456789abcdef0123456789abcdef"
        substituted = BlueprintInputs(
            bp, {"use_blueprint": {"path": f.name, "input": inputs}}
        ).async_substitute()
        with patch.object(device_action, "async_validate_action_config", _phone_action):
            await async_validate_config_item(hass, f.stem, substituted)
    assert len(sent_to_phone) >= len(files)
