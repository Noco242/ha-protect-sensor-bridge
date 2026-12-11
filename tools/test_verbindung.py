#!/usr/bin/env python3
"""Testet die Verbindung zur UniFi-Konsole – ohne Home Assistant.

Benötigt nur Python 3.10+ und aiohttp:   pip install aiohttp
Aufruf:                                  python test_verbindung.py

Gibt eine Übersicht aller Protect-Sensoren aus und speichert die Rohdaten
(MAC-Adressen geschwärzt) in sensoren.json. Diese Datei hilft bei der
Weiterentwicklung der Integration.
"""

import asyncio
import getpass
import json
import sys

import aiohttp

REDACT = {"mac", "host", "ip", "bluetoothConnectionState", "bridge", "camera"}


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("***" if k in REDACT else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    return obj


async def main() -> int:
    host = input("IP/Host der UniFi-Konsole: ").strip()
    user = input("Lokaler Benutzername: ").strip()
    pw = getpass.getpass("Passwort: ")
    base = f"https://{host}"

    jar = aiohttp.CookieJar(unsafe=True)
    async with aiohttp.ClientSession(cookie_jar=jar) as s:
        print("\n1) Anmeldung …")
        async with s.post(f"{base}/api/auth/login", ssl=False,
                          json={"username": user, "password": pw, "rememberMe": True, "token": ""}) as r:
            if r.status != 200:
                print(f"   FEHLER: HTTP {r.status}. 499 = 2FA aktiv, 401/403 = Daten falsch.")
                return 1
            csrf = r.headers.get("X-Updated-CSRF-Token") or r.headers.get("X-CSRF-Token")
        print("   ok")

        print("2) Sensoren abrufen …")
        headers = {"X-CSRF-Token": csrf} if csrf else {}
        async with s.get(f"{base}/proxy/protect/api/sensors", ssl=False, headers=headers) as r:
            if r.status != 200:
                print(f"   FEHLER: HTTP {r.status}")
                return 1
            sensors = await r.json(content_type=None)
        print(f"   {len(sensors)} Sensor(en) gefunden\n")

    for sensor in sensors:
        print(f"• {sensor.get('name')}  [{sensor.get('marketName') or sensor.get('type')}]  "
              f"Status: {sensor.get('state')}")
        for group in ("stats", "airQuality"):
            for key, item in (sensor.get(group) or {}).items():
                if isinstance(item, dict) and item.get("value") is not None:
                    print(f"    {group}.{key}: {item['value']} ({item.get('status')})")
        battery = (sensor.get("batteryStatus") or {}).get("percentage")
        if battery is not None:
            print(f"    Batterie: {battery} %")
        for key, value in sensor.items():
            if key in ("isOpened", "isMotionDetected") or key.endswith(("DetectedAt", "TriggeredAt")):
                print(f"    {key}: {value}")
        print()

    with open("sensoren.json", "w", encoding="utf-8") as f:
        json.dump(redact(sensors), f, indent=2, ensure_ascii=False)
    print("Rohdaten gespeichert in sensoren.json")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.exit(asyncio.run(main()))
