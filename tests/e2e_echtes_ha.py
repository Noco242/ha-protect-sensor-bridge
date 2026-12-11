"""Ende-zu-Ende: echtes Home Assistant + echte Integration + nachgebaute UniFi-Konsole (HTTPS).

Benötigt ein selbst signiertes Zertifikat unter /tmp/fakeconsole/{c,k}.pem und einen
HA-Config-Ordner /tmp/hacfg mit custom_components/protect_sensor_bridge (Symlink)."""
import asyncio, copy, logging, ssl, sys
sys.path.insert(0, "/tmp/hacfg")  # macht HA beim normalen Start selbst
from aiohttp import web
import homeassistant
from homeassistant import bootstrap, config_entries
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.runner import RuntimeConfig

DOMAIN = "protect_sensor_bridge"
NULL = {"value": None, "status": "unknown"}
SENSORS = [
 {"id": "aq1", "name": "Büro Luft", "marketName": "UP-AirQuality", "state": "CONNECTED", "mac": "AA:BB",
  "stats": {"temperature": NULL, "humidity": NULL, "light": NULL},
  "airQuality": {"aqi": {"value": 42, "status": "safe"}, "co2": {"value": 612, "status": "safe"},
                 "tvoc": {"value": 100, "status": "neutral"}, "voc": {"value": 98, "status": "neutral"},
                 "nox": {"value": 1, "status": "safe"}, "vape": {"value": 0, "status": "safe"},
                 "pm1p0": {"value": 2, "status": "safe"}, "pm2p5": {"value": 3.1, "status": "safe"},
                 "pm4p0": {"value": 3.5, "status": "safe"}, "pm10p0": {"value": 4, "status": "safe"},
                 "temperature": {"value": 21.4, "status": "neutral"}, "humidity": {"value": 45, "status": "neutral"}}},
 {"id": "door", "name": "Haustür", "marketName": "USL-Entry", "state": "CONNECTED", "isOpened": True,
  "batteryStatus": {"percentage": 88, "isLow": False}, "stats": {"temperature": NULL}, "tamperingDetectedAt": None},
 {"id": "env", "name": "Keller", "marketName": "USL-Environmental", "state": "CONNECTED",
  "stats": {"temperature": {"value": 12.5, "status": "neutral"}, "humidity": {"value": 70, "status": "high"},
            "light": {"value": 3, "status": "neutral"}},
  "leakDetectedAt": 1765440000000, "batteryStatus": {"percentage": 100, "isLow": False}},
 {"id": "smoke", "name": "Flur Rauchmelder", "marketName": "USL-SmokeCO", "state": "CONNECTED",
  "smokeDetectedAt": None, "coDetectedAt": None, "batteryStatus": {"percentage": 5, "isLow": True}},
 {"id": "pir", "name": "Garage", "marketName": "USL-Motion", "state": "CONNECTED", "isMotionDetected": False,
  "motionDetectedAt": 123, "glassBreakDetectedAt": None, "batteryStatus": {"percentage": 60, "isLow": False}},
]
console = {"data": copy.deepcopy(SENSORS), "logins": 0, "requests": 0}

async def login(req):
    body = await req.json()
    if body.get("password") != "geheim":
        return web.Response(status=401)
    console["logins"] += 1
    r = web.json_response({}, headers={"X-CSRF-Token": "csrf"})
    r.set_cookie("TOKEN", "abc", secure=True, httponly=True)
    return r

async def sensors(req):
    if req.cookies.get("TOKEN") != "abc":
        return web.Response(status=401)
    console["requests"] += 1
    return web.json_response(console["data"])

warnings = []
class Catch(logging.Handler):
    def emit(self, rec):
        msg = rec.getMessage()
        if rec.levelno >= logging.WARNING and DOMAIN in (rec.name + msg) and "has not been tested" not in msg:
            warnings.append(f"{rec.levelname} {rec.name}: {msg}")

ok_count = 0
def check(label, cond):
    global ok_count
    print(("  ✔ " if cond else "  ✘ ") + label)
    if not cond:
        raise SystemExit(f"FEHLGESCHLAGEN: {label}")
    ok_count += 1

async def main():
    app = web.Application()
    app.router.add_post("/api/auth/login", login)
    app.router.add_get("/proxy/protect/api/sensors", sensors)
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain("/tmp/fakeconsole/c.pem", "/tmp/fakeconsole/k.pem")
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8443, ssl_context=ctx).start()

    hass = await bootstrap.async_setup_hass(RuntimeConfig(config_dir="/tmp/hacfg", skip_pip=True))
    logging.getLogger().addHandler(Catch())
    await hass.async_start()
    print(f"Home Assistant {HA_VERSION} gestartet (Python {sys.version.split()[0]})\n")

    print("Einrichtungsdialog:")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    check("Formular wird angezeigt", flow["type"] == "form")
    base = {"host": "127.0.0.1", "username": "ha", "port": 8443, "verify_ssl": False}
    r = await hass.config_entries.flow.async_configure(flow["flow_id"], {**base, "password": "falsch"})
    check("falsches Passwort -> invalid_auth", r.get("errors") == {"base": "invalid_auth"})
    r = await hass.config_entries.flow.async_configure(flow["flow_id"], {**base, "password": "geheim"})
    check("richtiges Passwort -> Eintrag erstellt", r["type"] == "create_entry")
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    check("Integration geladen", entry.state is config_entries.ConfigEntryState.LOADED)

    ents = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    devs = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    check(f"5 Geräte angelegt ({', '.join(d.name for d in devs)})", len(devs) == 5)
    print(f"  → {len(ents)} Entitäten angelegt")
    def st(uid, platform="sensor"):
        eid = er.async_get(hass).async_get_entity_id(platform, DOMAIN, uid)
        return hass.states.get(eid) if eid else None

    print("\nWerte:")
    s = st("aq1_airQuality_co2_value")
    check(f"CO₂ = {s.state} {s.attributes.get('unit_of_measurement')} (Status {s.attributes.get('status')})",
          s.state == "612" and s.attributes["unit_of_measurement"] == "ppm")
    check(f"PM2.5 = {st('aq1_airQuality_pm2p5_value').state} µg/m³", st("aq1_airQuality_pm2p5_value").state == "3.1")
    check(f"Luftqualität Temperatur = {st('aq1_airQuality_temperature_value').state} °C",
          st("aq1_airQuality_temperature_value").state == "21.4")
    check("leere stats-Werte beim AirQuality nicht angelegt", st("aq1_stats_temperature_value") is None)
    check("Haustür offen", st("door_isOpened", "binary_sensor").state == "on")
    check("Keller: Wasser erkannt", st("env_leakDetectedAt", "binary_sensor").state == "on")
    check(f"Keller Helligkeit = {st('env_stats_light_value').state} lx", st("env_stats_light_value").state == "3")
    check("Rauchmelder: kein Rauch", st("smoke_smokeDetectedAt", "binary_sensor").state == "off")
    check("Rauchmelder: Batterie schwach", st("smoke_batteryStatus_isLow", "binary_sensor").state == "on")
    check("Glasbruch-Sensor automatisch erkannt", st("pir_glassBreakDetectedAt", "binary_sensor") is not None)

    print("\nAktualisierung über die Konsole:")
    d = console["data"]
    d[0]["airQuality"]["co2"]["value"] = 1450
    d[1]["isOpened"] = False
    d[3]["smokeDetectedAt"] = 1765450000000
    d[1]["stats"]["temperature"] = {"value": 19.5, "status": "neutral"}
    d[4]["state"] = "DISCONNECTED"
    await entry.runtime_data.async_refresh(); await hass.async_block_till_done()
    check("CO₂ steigt auf 1450", st("aq1_airQuality_co2_value").state == "1450")
    check("Haustür geschlossen", st("door_isOpened", "binary_sensor").state == "off")
    check("Rauch erkannt", st("smoke_smokeDetectedAt", "binary_sensor").state == "on")
    check("neuer Wert (Tür-Temperatur) automatisch ergänzt", st("door_stats_temperature_value").state == "19.5")
    check("getrennter Sensor -> nicht verfügbar", st("pir_isMotionDetected", "binary_sensor").state == "unavailable")

    print("\nSitzung läuft ab:")
    before = console["logins"]
    entry.runtime_data.client._session.cookie_jar.clear()
    await entry.runtime_data.async_refresh(); await hass.async_block_till_done()
    check("automatisch neu angemeldet", console["logins"] == before + 1 and entry.runtime_data.last_update_success)

    print("\nOptionen & Diagnose:")
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"scan_interval": 15})
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    check("Intervall auf 15 s geändert und neu geladen",
          entry.runtime_data.update_interval.total_seconds() == 15 and entry.state is config_entries.ConfigEntryState.LOADED)
    from custom_components.protect_sensor_bridge.diagnostics import async_get_config_entry_diagnostics
    diag = await async_get_config_entry_diagnostics(hass, entry)
    check("Diagnose ohne Passwort/MAC", diag["entry"]["password"] == "**REDACTED**" and diag["sensors"]["aq1"]["mac"] == "**REDACTED**")

    print("\nEntfernen:")
    check("Integration sauber entladen", await hass.config_entries.async_unload(entry.entry_id))

    await hass.async_stop(); await runner.cleanup()
    print(f"\nErgebnis: {ok_count} Prüfungen bestanden, Warnungen der Integration im Log: {len(warnings)}")
    for w in warnings: print("  ", w)

asyncio.run(main())
