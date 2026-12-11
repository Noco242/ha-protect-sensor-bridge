"""Diagnose, Fehlermeldungen und restliche Assistenten-Wege."""
import copy
import json
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.protect_sensor_bridge import api
from custom_components.protect_sensor_bridge.const import DOMAIN
from custom_components.protect_sensor_bridge.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)

from .test_integration import DATA, GET, PROBE, SENSORS, _device, _eid, _setup


async def test_diagnostics_hide_secrets(hass: HomeAssistant) -> None:
    data = copy.deepcopy(SENSORS)
    data["aq1"]["mac"] = "70A741112233"
    entry = await _setup(hass, data)
    # Fehlermeldung mit Adresse und Benutzername darin
    with patch(GET, side_effect=api.CannotConnect("Cannot connect to host 192.168.1.1:443 as ha")):
        await entry.runtime_data.async_refresh()

    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diag, ensure_ascii=False)
    for secret in ("192.168.1.1", '"x"', "70A741112233"):
        assert secret not in text, secret
    assert '"ha"' not in text and " as ha" not in text
    assert diag["entry"]["password"] == "**REDACTED**" and diag["entry"]["host"] == "**REDACTED**"
    assert diag["integration_version"]
    assert diag["status"]["last_update_success"] is False
    assert diag["status"]["last_error"].startswith("UpdateFailed")
    assert diag["status"]["sensor_count"] == 5
    assert {i["type"] for i in diag["repair_issues"]} >= {"battery_low"}
    aq = diag["sensors"]["aq1"]
    assert aq["raw"]["airQuality"]["co2"]["value"] == 612
    fields = {e["field"] for e in aq["entities"]}
    assert "airQuality_co2_value" in fields and "airQuality_rating" in fields

    device = _device(hass, entry, "door")
    dev = await async_get_device_diagnostics(hass, entry, device)
    assert dev["sensors"]["door"]["in_unifi_protect"] is True
    assert {"field": "isOpened", "platform": "binary_sensor", "disabled": False, "state": "unavailable"} in (
        dev["sensors"]["door"]["entities"]
    )


async def test_device_diagnostics_removed_sensor(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    data = copy.deepcopy(SENSORS)
    del data["door"]
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
    device = _device(hass, entry, "door")
    dev = await async_get_device_diagnostics(hass, entry, device)
    door = dev["sensors"]["door"]
    assert door["in_unifi_protect"] is False and door["raw"] is None
    assert any(e["field"] == "isOpened" for e in door["entities"])  # Entitäten gibt es noch


async def test_unreachable_console_retries(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="192.168.1.1")
    entry.add_to_hass(hass)
    with patch(GET, side_effect=api.CannotConnect("weg")):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY
    # Übersetzte Fehlermeldung statt englischem Rohtext
    assert entry.reason and "weg" in entry.reason


async def test_new_sensor_notification_english(hass: HomeAssistant) -> None:
    from homeassistant.components import persistent_notification as pn

    hass.config.language = "en"
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    data = copy.deepcopy(SENSORS)
    data["new"] = {"id": "new", "name": "Shed", "type": "sensor", "state": "CONNECTED", "isOpened": True}
    with patch(GET, return_value=data):
        await entry.runtime_data.async_refresh()
    note = pn._async_get_or_create_notifications(hass)[f"{DOMAIN}_new_new"]  # noqa: SLF001
    assert note["title"] == "New UniFi Protect sensor" and "Shed" in note["message"]


async def test_unknown_timestamp_field(hass: HomeAssistant) -> None:
    data = copy.deepcopy(SENSORS)
    data["door"]["somethingNewTriggeredAt"] = 1765440000000
    await _setup(hass, data)
    state = hass.states.get(_eid(hass, "door", "somethingNewTriggeredAt", "binary_sensor"))
    assert state.state == "on" and state.attributes["device_class"] == "problem"


async def test_rating_without_data() -> None:
    from custom_components.protect_sensor_bridge.sensor import air_quality_rating

    assert air_quality_rating(None) == (None, None)


async def test_flow_invalid_host_and_ssdp(hass: HomeAssistant) -> None:
    from custom_components.protect_sensor_bridge.config_flow import parse_host

    assert parse_host("https://[zz") is None
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"host": "ab cd"})
    assert r["errors"] == {"host": "invalid_host"}

    try:
        from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo
    except ImportError:  # ältere Home-Assistant-Versionen
        from homeassistant.components.ssdp import SsdpServiceInfo
    info = SsdpServiceInfo(ssdp_usn="x", ssdp_st="x", ssdp_location="http://10.0.0.5:80/desc.xml", upnp={})
    with patch(PROBE, return_value=True):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "ssdp"}, data=info)
    assert r["step_id"] == "discovery_confirm" and r["description_placeholders"] == {"host": "10.0.0.5"}
    no_location = SsdpServiceInfo(ssdp_usn="y", ssdp_st="y", ssdp_location=None, upnp={})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "ssdp"}, data=no_location)
    assert r["type"] == "abort" and r["reason"] == "not_unifi_os"


async def test_discovery_same_host_other_id(hass: HomeAssistant) -> None:
    """Älterer Eintrag ohne passende ID, aber gleiche Adresse -> nicht noch einmal melden."""
    MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="alt").add_to_hass(hass)
    try:
        from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
    except ImportError:
        from homeassistant.components.dhcp import DhcpServiceInfo
    info = DhcpServiceInfo(ip="192.168.1.1", hostname="udm", macaddress="e063da000000")
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "dhcp"}, data=info)
    assert r["type"] == "abort" and r["reason"] == "already_configured"


async def test_reauth_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    r = await entry.start_reauth_flow(hass)
    assert r["step_id"] == "reauth_confirm"
    with patch(GET, side_effect=api.InvalidAuth("x")):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": "ha", "password": "falsch"})
    assert r["errors"] == {"base": "invalid_auth"}
    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"username": " neu ", "password": "neu"})
        await hass.async_block_till_done()
    assert r["type"] == "abort" and r["reason"] == "reauth_successful"
    assert entry.data["username"] == "neu" and entry.data["password"] == "neu"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["step_id"] == "init"
    with patch(GET, return_value=copy.deepcopy(SENSORS)):
        r = await hass.config_entries.options.async_configure(r["flow_id"], {"scan_interval": 15})
        await hass.async_block_till_done()
    assert r["type"] == "create_entry" and entry.options["scan_interval"] == 15
    assert entry.runtime_data.update_interval.total_seconds() == 15  # neu geladen


async def test_unload(hass: HomeAssistant) -> None:
    entry = await _setup(hass, copy.deepcopy(SENSORS))
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.NOT_LOADED
