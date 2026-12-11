"""Tests für den API-Client mit nachgestellten Antworten der UniFi-Konsole."""
import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.protect_sensor_bridge import api
from custom_components.protect_sensor_bridge.const import LOGIN_PATH, SENSORS_PATH

BASE = "https://192.168.1.1"
LOGIN = BASE + LOGIN_PATH
SENSORS = BASE + SENSORS_PATH


_SESSIONS: list[aiohttp.ClientSession] = []


@pytest.fixture(autouse=True)
async def _close_sessions():
    yield
    while _SESSIONS:
        await _SESSIONS.pop().close()


def _session(hass: HomeAssistant, mock: AiohttpClientMocker) -> aiohttp.ClientSession:
    session = mock.create_session(hass.loop)
    _SESSIONS.append(session)
    return session


def _client(hass: HomeAssistant, mock: AiohttpClientMocker, port: int = 443) -> api.UniFiProtectClient:
    return api.UniFiProtectClient(_session(hass, mock), "192.168.1.1", "ha", "pw", port=port)


async def test_login_and_sensors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post(LOGIN, json={}, headers={"X-CSRF-Token": "abc"})
    aioclient_mock.get(
        SENSORS,
        json=[{"id": "s1", "name": "A"}, {"name": "ohne id"}, "kaputt"],
        headers={"X-Updated-CSRF-Token": "neu"},
    )
    client = _client(hass, aioclient_mock)
    assert await client.get_sensors() == {"s1": {"id": "s1", "name": "A"}}
    # Anmeldedaten gehen nur an den Login, das CSRF-Token wird mitgeschickt
    method, url, payload, headers = aioclient_mock.mock_calls[0][:4]
    assert method == "POST" and payload["username"] == "ha" and payload["password"] == "pw"
    assert aioclient_mock.mock_calls[1][3]["X-CSRF-Token"] == "abc"
    # Zweite Abfrage: keine neue Anmeldung, aktualisiertes Token
    await client.get_sensors()
    assert [c[0] for c in aioclient_mock.mock_calls] == ["POST", "GET", "GET"]
    assert aioclient_mock.mock_calls[2][3]["X-CSRF-Token"] == "neu"


async def test_other_port(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post("https://192.168.1.1:8443" + LOGIN_PATH, json={})
    aioclient_mock.get("https://192.168.1.1:8443" + SENSORS_PATH, json=[])
    assert await _client(hass, aioclient_mock, port=8443).get_sensors() == {}


@pytest.mark.parametrize(
    ("status", "exc"),
    [
        (401, api.InvalidAuth),
        (403, api.InvalidAuth),
        (499, api.TwoFactorRequired),
        (404, api.NotUniFiOS),
        (405, api.NotUniFiOS),
        (500, api.CannotConnect),
    ],
)
async def test_login_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int, exc: type[Exception]
) -> None:
    aioclient_mock.post(LOGIN, status=status)
    with pytest.raises(exc):
        await _client(hass, aioclient_mock).login()


async def test_login_unreachable(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post(LOGIN, exc=aiohttp.ClientError("weg"))
    with pytest.raises(api.CannotConnect):
        await _client(hass, aioclient_mock).login()


async def test_session_expired_relogin(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """401 bei der Abfrage -> einmal neu anmelden; bleibt es bei 401, fehlt die Berechtigung."""
    aioclient_mock.post(LOGIN, json={})
    aioclient_mock.get(SENSORS, status=401)
    with pytest.raises(api.NoPermission):
        await _client(hass, aioclient_mock).get_sensors()
    assert [c[0] for c in aioclient_mock.mock_calls] == ["POST", "GET", "POST", "GET"]


@pytest.mark.parametrize(
    ("kwargs", "exc"),
    [
        ({"status": 403}, api.NoPermission),
        ({"status": 404}, api.ProtectNotFound),
        ({"status": 502}, api.CannotConnect),
        ({"exc": aiohttp.ClientError("weg")}, api.CannotConnect),
        ({"exc": TimeoutError()}, api.CannotConnect),
        ({"text": "<html>kein json</html>"}, api.UniFiProtectError),
        ({"json": {"nicht": "liste"}}, api.UniFiProtectError),
    ],
)
async def test_sensor_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict, exc: type[Exception]
) -> None:
    aioclient_mock.post(LOGIN, json={})
    aioclient_mock.get(SENSORS, **kwargs)
    with pytest.raises(exc):
        await _client(hass, aioclient_mock).get_sensors()


async def test_reachable_and_probe(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    session = _session(hass, aioclient_mock)
    aioclient_mock.get("https://10.0.0.1/", status=200)
    aioclient_mock.get("https://10.0.0.1" + SENSORS_PATH, status=401)
    aioclient_mock.get("https://10.0.0.2:8443/", exc=aiohttp.ClientError("weg"))
    aioclient_mock.get("https://10.0.0.2:8443" + SENSORS_PATH, exc=aiohttp.ClientError("weg"))
    aioclient_mock.get("https://10.0.0.3" + SENSORS_PATH, status=200)

    await api.check_reachable(session, "10.0.0.1")
    with pytest.raises(api.CannotConnect):
        await api.check_reachable(session, "10.0.0.2", 8443)
    assert await api.probe_protect(session, "10.0.0.1") is True        # Konsole mit Protect
    assert await api.probe_protect(session, "10.0.0.2", 8443) is False  # nicht erreichbar
    assert await api.probe_protect(session, "10.0.0.3") is False        # anderes Gerät
