# Sensor Bridge für UniFi Protect

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml)

Home-Assistant-Integration, die **alle** in UniFi Protect eingebundenen Sensoren
ausliest, auch die Werte, die die offizielle UniFi-Protect-Integration (noch)
nicht liefert. Wichtigster Fall ist der **UP-AirQuality** (CO₂, AQI, VOC/TVOC,
NOx, Feinstaub, Vape-Index).

> Dieses Projekt ist nicht mit Ubiquiti Inc. verbunden. UniFi ist eine Marke von Ubiquiti Inc.

## Funktionen

Pro Sensor wird ein Gerät angelegt. Die Entitäten werden **automatisch** aus den
Daten der Konsole erkannt:

| Daten der Konsole | Entitäten in Home Assistant |
|---|---|
| `stats.*` | Temperatur, Luftfeuchtigkeit, Helligkeit |
| `airQuality.*` | AQI, CO₂, VOC, TVOC, NOx, Vape-Index, PM1 / PM2.5 / PM4 / PM10, Temperatur, Luftfeuchtigkeit |
| `batteryStatus` | Batterie (%), Batterie schwach |
| `isOpened` / `isMotionDetected` | Kontakt (Tür/Fenster), Bewegung |
| `…DetectedAt` / `…TriggeredAt` | Wasser, Sabotage, Rauch, CO, Glasbruch, Alarm, … |
| `bluetoothConnectionState.signalStrength` | Signalstärke (standardmäßig deaktiviert) |

- Werte, die `null` sind, werden nicht angelegt. Sie erscheinen von selbst, sobald
  der Sensor einen Wert liefert.
- Unbekannte neue Messwerte bekommen einen allgemeinen Sensor, damit neue Geräte
  ohne Update zumindest Rohwerte liefern.
- Der Status von Ubiquiti (`safe`, `neutral`, `high`, …) steht als Attribut `status`
  an jedem Messwert. Bei Erkennungen steht der Zeitpunkt im Attribut `seit`.

## Voraussetzungen

- Home Assistant **2024.12** oder neuer. Das eigene Integrations-Symbol wird ab **2026.3** angezeigt.
- UniFi-Konsole mit UniFi Protect, Sensoren adoptiert
- Ein **lokaler** UniFi-OS-Benutzer **ohne 2FA**:
  UniFi OS → *Admins & Users* → Admin hinzufügen → *Restrict to local access only*,
  Rolle für Protect: *View Only*

## Installation

### Über HACS (empfohlen)

1. HACS öffnen → ⋮ → **Benutzerdefinierte Repositories**
2. Repository `https://github.com/noco242/ha-protect-sensor-bridge`, Typ **Integration**, hinzufügen
3. **Sensor Bridge für UniFi Protect** suchen und herunterladen
4. Home Assistant neu starten

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=noco242&repository=ha-protect-sensor-bridge&category=integration)

### Manuell

Ordner `custom_components/protect_sensor_bridge` nach `<config>/custom_components/`
kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → **Sensor Bridge für UniFi Protect***

| Feld | Beschreibung |
|---|---|
| Host / IP der Konsole | z. B. `192.168.1.1` |
| Benutzername / Passwort | lokaler Benutzer ohne 2FA |
| Port | Standard `443` |
| SSL-Zertifikat prüfen | aus lassen, die Konsole nutzt ein selbst signiertes Zertifikat |

Das Abfrageintervall (Standard 30 s, mindestens 10 s) lässt sich unter
*Konfigurieren* ändern.

## Funktionsweise

Die Integration meldet sich wie die Weboberfläche an der Konsole an
(`/api/auth/login`) und fragt regelmäßig `/proxy/protect/api/sensors` ab. Alles
läuft lokal, ohne Cloud. Die offizielle *Integration API* mit API-Key wird nicht
genutzt, weil sie z. B. das `airQuality`-Objekt des UP-AirQuality nicht ausliefert.

**Hinweis:** Diese Schnittstelle ist nicht offiziell dokumentiert und kann sich
mit Protect-Updates ändern. Early-Access-Versionen von Protect werden nicht
gezielt unterstützt.

## Fehlersuche

- *Anmeldung fehlgeschlagen*: Passwort prüfen. Bei aktivem 2FA einen lokalen Benutzer ohne 2FA anlegen.
- *Sensor fehlt oder wird falsch erkannt*: Integration → ⋮ → **Diagnose herunterladen**
  und als Issue anhängen. Passwörter und MAC-Adressen werden dabei entfernt.
- Ohne Home Assistant testen:
  ```bash
  pip install aiohttp
  python tools/test_verbindung.py
  ```
  Das Skript zeigt alle Sensoren und speichert die Rohdaten in `sensoren.json`.

## Entwicklung

```bash
pip install pytest-homeassistant-custom-component
pytest tests
```

## Lizenz

[MIT](LICENSE)
