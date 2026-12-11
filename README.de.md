# Sensor Bridge für UniFi Protect

🇬🇧 [English](README.md) · 🇩🇪 **Deutsch**

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml)
[![Tests](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/tests.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/tests.yml)

Home-Assistant-Integration, die **alle** in UniFi Protect eingebundenen Sensoren
ausliest, auch die Werte, die die offizielle UniFi-Protect-Integration (noch)
nicht liefert. Wichtigster Fall ist der **UP-AirQuality** (CO₂, AQI, VOC/TVOC,
NOx, Feinstaub, Vape-Index).

> Dieses Projekt ist nicht mit Ubiquiti Inc. verbunden. UniFi ist eine Marke von Ubiquiti Inc.

## Unterstützte Geräte

Unterstützt wird jedes Gerät, das in UniFi Protect unter **Sensoren** auftaucht, zum Beispiel:

- **UP-AirQuality** (Luftqualitätssensor)
- Kontaktsensoren von UniFi Protect (Türen, Fenster)
- Bewegungsmelder, auch mit Glasbrucherkennung
- Umweltsensoren (Temperatur, Luftfeuchtigkeit, Helligkeit) und Wassermelder
- Rauch- und CO-Melder

Neue Sensormodelle funktionieren ohne Update, solange Protect ihre Werte im üblichen
Format liefert (siehe *Funktionen*).

**Nicht unterstützt:** Kameras, Türklingeln, Gongs, Lampen, Schlösser und Viewer. Dafür gibt
es die offizielle [UniFi-Protect-Integration](https://www.home-assistant.io/integrations/unifiprotect/).
Beide Integrationen können gleichzeitig laufen.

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
| `airQuality.*` (Bewertung aller Messwerte) | **Luftqualität** als Ampel: gut / mittel / schlecht |

- Werte, die `null` sind, werden nicht angelegt. Sie erscheinen von selbst, sobald
  der Sensor einen Wert liefert.
- Unbekannte neue Messwerte bekommen einen allgemeinen Sensor, damit neue Geräte
  ohne Update zumindest Rohwerte liefern.
- Der Status von Ubiquiti (`safe`, `neutral`, `high`, …) steht als Attribut `status`
  an jedem Messwert. Bei Erkennungen steht der Zeitpunkt im Attribut `since` („Seit“).
- **Neue Sensoren**, die du in UniFi Protect hinzufügst, erscheinen nach wenigen Sekunden
  automatisch. Dazu kommt eine Benachrichtigung mit Link zum Gerät, damit du gleich
  einen Bereich zuweisen kannst.
- **Entfernte Sensoren**: Ein Reparatur-Hinweis meldet das, danach lässt sich das alte
  Gerät in Home Assistant löschen. Automatisch gelöscht wird nichts, damit bei einem
  kurzen Aussetzer der Konsole keine Namen und Bereiche verloren gehen.
- Der Sensor **Luftqualität** fasst die Bewertung von Ubiquiti für alle Messwerte
  zusammen (AQI, CO₂, VOC, NOx, Feinstaub): Der schlechteste Wert entscheidet. Das
  Attribut `cause` („Ursache“) zeigt, welcher Wert verantwortlich ist.
- Oberfläche und alle Entitätsnamen gibt es auf Deutsch und Englisch, passend zur
  eingestellten Sprache in Home Assistant.
- Eine fertige **Dashboard-Karte** für die Luftqualität (siehe unten).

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

Meist **findet Home Assistant die Konsole von selbst** und zeigt sie unter
*Einstellungen → Geräte & Dienste* als *Entdeckt* an. Dann einfach auf **Hinzufügen** klicken.
Sonst: *Einstellungen → Geräte & Dienste → Integration hinzufügen → **Sensor Bridge für UniFi Protect***
oder über diesen Knopf:

[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=protect_sensor_bridge)

Ist die offizielle Integration UniFi Protect oder UniFi Network schon eingerichtet,
wird die Adresse automatisch vorausgefüllt.

Ein Assistent führt in drei Schritten durch die Einrichtung und prüft jede Eingabe sofort:

1. **Konsole finden**: IP-Adresse eingeben, z. B. `192.168.1.1`. Eine aus dem Browser
   kopierte Adresse wie `https://192.168.1.1/protect/dashboard` wird automatisch bereinigt,
   ein abweichender Port kann als `192.168.1.1:8443` angegeben werden.
2. **Anmelden**: mit einem **lokalen Benutzer** ohne Zwei-Faktor-Anmeldung
   (UniFi OS → *Admins & Users* → *Create New Admin* → *Restrict to Local Access Only*,
   bei Protect mindestens *View Only*).
3. **Fertig**: Der Assistent zeigt alle gefundenen Sensoren an und fragt nach dem
   Abfrageintervall (Standard 5 s, mindestens 5 s, später unter *Konfigurieren* änderbar).

Bei Problemen nennt der Assistent die genaue Ursache, zum Beispiel: Adresse nicht
erreichbar, keine UniFi-Konsole, Cloud-Adresse statt IP, falsches Passwort, 2FA aktiv,
keine Berechtigung für Protect oder Protect nicht installiert.

### Adresse oder Benutzer später ändern

Ändert sich die IP der Konsole oder soll ein anderer Benutzer verwendet werden:
*Einstellungen → Geräte & Dienste → Sensor Bridge für UniFi Protect → ⋮ → **Neu konfigurieren***.
Alle Geräte, Entitäten, Namen und Bereiche bleiben erhalten. Bleibt das Passwortfeld leer,
wird das bisherige Passwort behalten.

### Angaben beim Einrichten

| Feld | Bedeutung |
|---|---|
| Adresse | IP-Adresse oder Hostname der UniFi-Konsole, auf Wunsch mit Port (`192.168.1.1:8443`) |
| Benutzername | Lokaler UniFi-OS-Benutzer (kein UI.com-Konto, ohne 2FA) |
| Passwort | Passwort dieses Benutzers. Es wird nur in Home Assistant gespeichert. |

### Optionen

*Einstellungen → Geräte & Dienste → Sensor Bridge für UniFi Protect → **Konfigurieren***

| Option | Standard | Bereich | Bedeutung |
|---|---|---|---|
| Abfrageintervall | 5 s | 5 – 3600 s | Wie oft die Konsole nach neuen Werten gefragt wird |

## Wie oft kommen neue Werte?

Die Integration fragt die Konsole im Abfrageintervall (Standard: alle 5 Sekunden) nach
allen Sensoren, alles in einer einzigen Anfrage. Ein geöffnetes Fenster oder ein
gemeldetes Leck ist also spätestens nach einem Intervall in Home Assistant zu sehen.

Ist die Konsole nicht erreichbar, werden alle Entitäten *nicht verfügbar* und im Protokoll
steht genau ein Eintrag; ein zweiter folgt, sobald sie wieder da ist. Wurde das Passwort
geändert, startet Home Assistant von selbst die erneute Anmeldung.

## Reparatur-Hinweise

Probleme meldet die Integration unter *Einstellungen → **Reparaturen***, jeweils mit
einer kurzen Erklärung, was zu tun ist. Die Hinweise verschwinden von selbst, sobald
das Problem behoben ist:

- ein Sensor ist länger als 30 Minuten offline
- die Batterie eines Sensors ist fast leer (10 % oder weniger, oder von Protect als schwach gemeldet)
- die Konsole liefert Daten in einem unerwarteten Format (z. B. nach einem Protect-Update)
- ein Sensor wurde aus UniFi Protect entfernt (mit Link, um das alte Gerät zu löschen)

## Fertige Automationen (Blueprints)

Mit einem Klick importieren, dann Sensoren und Handy auswählen:

| Blueprint | Was er macht | |
|---|---|---|
| CO₂ zu hoch – lüften | Benachrichtigung, wenn CO₂ über einem Grenzwert bleibt (Standard 1000 ppm), auf Wunsch auch, wenn die Luft wieder gut ist | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/co2_ventilate.yaml) |
| Wasser-, Rauch- oder CO-Alarm | Dringende Benachrichtigung (kritischer Hinweis auf dem iPhone, Alarmkanal unter Android) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/alarm_leak_smoke.yaml) |
| Tür oder Fenster zu lange offen | Benachrichtigung, wenn eine Tür oder ein Fenster offen bleibt (Standard 10 Minuten), auf Wunsch mit Erinnerungen; verschwindet vom Handy, sobald geschlossen wird | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/door_open_too_long.yaml) |
| Batterie schwach | Erinnerung, wenn eine Sensorbatterie unter einen Grenzwert fällt (Standard 15 %) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/battery_low.yaml) |

Die Blueprints brauchen die Home-Assistant-App auf dem Handy. Die Texte der Blueprints
sind auf Englisch; Titel und Nachricht lassen sich beim CO₂- und beim Tür-Blueprint beim Einrichten anpassen.

## Dashboard-Karte für die Luftqualität

<img src="docs/dashboard_air_quality_de.png" alt="Dashboard-Karte: Luftqualität, Lüften-Hinweis, CO₂-Tacho, Messwerte und 24-Stunden-Verlauf" width="360">

Eine fertige Karte für den UP-AirQuality, nur aus eingebauten Karten von Home Assistant
(nichts zu installieren): Ampel für die Luftqualität, ein Hinweis *Bitte lüften*, der nur
bei schlechter Luft erscheint (mit Ursache), ein CO₂-Tacho (grün unter 1000 ppm, gelb bis
1400 ppm, rot darüber), Feinstaub PM2.5, VOC-Index, Temperatur, Luftfeuchtigkeit und der
Verlauf der letzten 24 Stunden.

1. Dashboard öffnen → ✏️ **Bearbeiten** → **Karte hinzufügen** → **Manuell**.
2. Den YAML-Text unten einfügen (auch in [`examples/dashboard_air_quality.de.yaml`](examples/dashboard_air_quality.de.yaml)).
3. Das Beispiel gehört zu einem Sensor namens **Büro**. Heißt deiner anders, ersetze
   überall `sensor.buro_` durch den Anfang deiner Entitäts-IDs (steht auf der Geräteseite),
   z. B. `sensor.schlafzimmer_`.

<details>
<summary>YAML anzeigen</summary>

```yaml
type: vertical-stack
cards:
  - type: heading
    heading: Luftqualität Büro
    icon: mdi:air-filter
  - type: tile
    entity: sensor.buro_luftqualitat
    name: Luftqualität
  - type: conditional
    conditions:
      - condition: state
        entity: sensor.buro_luftqualitat
        state: poor
    card:
      type: markdown
      content: >-
        ### 🪟 Bitte lüften

        Die Luft ist schlecht. Ausschlaggebend ist gerade
        **{{ {'co2': 'CO₂', 'aqi': 'der Luftqualitätsindex', 'voc': 'VOC', 'tvoc': 'TVOC',
        'nox': 'NOx', 'vape': 'Dampf (Vape)'}.get(state_attr('sensor.buro_luftqualitat', 'cause'),
        'Feinstaub') }}**.
  - type: gauge
    entity: sensor.buro_co2
    name: CO₂
    unit: ppm
    min: 400
    max: 2000
    needle: true
    severity:
      green: 400
      yellow: 1000
      red: 1400
  - type: grid
    columns: 2
    square: false
    cards:
      - type: tile
        entity: sensor.buro_feinstaub_pm2_5
        name: Feinstaub PM2.5
      - type: tile
        entity: sensor.buro_voc_index
        name: VOC-Index
      - type: tile
        entity: sensor.buro_temperatur
        name: Temperatur
      - type: tile
        entity: sensor.buro_luftfeuchtigkeit
        name: Luftfeuchtigkeit
  - type: history-graph
    title: Verlauf (24 Stunden)
    hours_to_show: 24
    entities:
      - entity: sensor.buro_co2
        name: CO₂
      - entity: sensor.buro_feinstaub_pm2_5
        name: PM2.5
```

</details>

## Anwendungsideen und Beispiele

- **Rechtzeitig lüften**: Erinnerung, wenn der CO₂-Wert im Büro oder Schlafzimmer zu hoch ist.
- **Wasserschaden**: sofortiger Alarm aufs Handy, sobald ein Wassermelder anschlägt.
- **Luftreiniger oder Lüfter**: automatisch einschalten, wenn die Luftqualität *schlecht* wird.
- **Fenster offen**: Heizung pausieren, solange ein Fensterkontakt offen ist.

Beispiel: Luftreiniger einschalten, solange die Luft schlecht ist.

```yaml
automation:
  - alias: "Luftreiniger an bei schlechter Luft"
    triggers:
      - trigger: state
        entity_id: sensor.buro_luftqualitat   # der Sensor "Luftqualität" deines Geräts
        to: "poor"                            # intern immer: good / moderate / poor
        for: "00:05:00"
    actions:
      - action: fan.turn_on
        target:
          entity_id: fan.luftreiniger
```

Die Entitäts-ID hängt vom Namen deines Sensors ab; du findest sie auf der Geräteseite.

## Funktionsweise

Die Integration meldet sich wie die Weboberfläche an der Konsole an
(`/api/auth/login`) und fragt regelmäßig `/proxy/protect/api/sensors` ab. Alles
läuft lokal, ohne Cloud. Die offizielle *Integration API* mit API-Key wird nicht
genutzt, weil sie z. B. das `airQuality`-Objekt des UP-AirQuality nicht ausliefert.

## Bekannte Grenzen

- Die Integration nutzt die **inoffizielle** Schnittstelle der Protect-Weboberfläche. Sie
  ist nicht dokumentiert und kann sich mit Protect-Updates ändern. Early-Access-Versionen
  von Protect werden nicht gezielt unterstützt. Ändert sich das Format, meldet sich ein
  Reparatur-Hinweis.
- Die Werte werden **abgefragt**, nicht gesendet: Änderungen erscheinen spätestens nach
  einem Abfrageintervall (Standard 5 s).
- Anmelden können sich nur **lokale** UniFi-OS-Benutzer ohne Zwei-Faktor-Anmeldung.
  UI.com-Cloud-Konten funktionieren nicht.
- Ändert sich die IP-Adresse der Konsole, trägst du die neue Adresse über
  **Neu konfigurieren** ein. Sie wird nicht automatisch übernommen.
- Aus UniFi Protect entfernte Sensoren werden nicht automatisch gelöscht (siehe *Reparatur-Hinweise*).

## Fehlersuche

- *Sensor fehlt oder wird falsch erkannt*: Integration → ⋮ → **Diagnose herunterladen**
  (oder dasselbe an einem einzelnen Gerät) und an ein
  [Issue](https://github.com/noco242/ha-protect-sensor-bridge/issues) anhängen. Die Datei
  enthält die Rohdaten der Sensoren, die daraus erzeugten Entitäten, offene
  Reparatur-Hinweise und den letzten Fehler. Benutzername, Passwort, Adresse der Konsole
  und MAC-Adressen werden entfernt.
- *Alle Entitäten nicht verfügbar*: Prüfen, ob die Konsole von Home Assistant aus
  erreichbar ist und die Adresse noch stimmt (**Neu konfigurieren**).
- *Anmeldung klappt plötzlich nicht mehr*: Passwort geändert oder 2FA für den Benutzer
  eingeschaltet. Home Assistant fragt dann von selbst nach der neuen Anmeldung.
- Ohne Home Assistant testen:
  ```bash
  pip install aiohttp
  python tools/test_verbindung.py
  ```
  Das Skript zeigt alle Sensoren und speichert die Rohdaten in `sensoren.json`.

## Integration entfernen

1. *Einstellungen → Geräte & Dienste → Sensor Bridge für UniFi Protect → ⋮ → **Löschen***.
   Alle Geräte und Entitäten der Integration werden entfernt.
2. Bei Installation über HACS: HACS → Sensor Bridge für UniFi Protect → ⋮ → **Entfernen**,
   danach Home Assistant neu starten.
3. Optional: den für Home Assistant angelegten lokalen Benutzer in UniFi OS löschen.

## Qualität

Eigene Integrationen werden von Home Assistant nicht offiziell bewertet. Gemessen an der
offiziellen [Qualitätsskala](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
erfüllt diese Integration alle Regeln für **Bronze** und **Silber**, 20 von 21 Regeln für
**Gold** und alle Regeln für **Platin** (siehe [`quality_scale.yaml`](custom_components/protect_sensor_bridge/quality_scale.yaml)).
Noch offen: eine geänderte IP der Konsole automatisch übernehmen.

Jede Änderung wird automatisch mit den Prüfungen von HACS und Home Assistant, mit einer
strengen Typprüfung (mypy) und mit den Tests geprüft (mindestens 95 % Testabdeckung).

## Entwicklung

```bash
pip install -r requirements_test.txt
mypy
pytest tests --cov=custom_components.protect_sensor_bridge
```

Neue Version veröffentlichen: Version in `manifest.json` setzen, Abschnitt in `CHANGELOG.md`
ergänzen, dann einen Tag wie `v0.6.0` hochladen. GitHub erstellt das Release (das HACS
braucht) automatisch.

## Hilfe und Mitmachen

- Fehler gefunden oder eine Idee? Öffne ein [Issue](https://github.com/noco242/ha-protect-sensor-bridge/issues/new/choose)
  – das Formular fragt alles Nötige ab. Bitte die Diagnosedatei anhängen.
- Sicherheitsproblem? Bitte nicht öffentlich melden, siehe [SECURITY.md](SECURITY.md).
- Lust, beim Code oder einem neuen Sensormodell zu helfen? Siehe [CONTRIBUTING.md](CONTRIBUTING.md)
  (auf Englisch, Fragen auf Deutsch sind willkommen).

## Lizenz

[MIT](LICENSE)
