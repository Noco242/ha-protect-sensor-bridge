# Sensor Bridge for UniFi Protect

🇬🇧 **English** · 🇩🇪 [Deutsch](README.de.md)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml)
[![Tests](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/tests.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/tests.yml)

Home Assistant integration that reads **all** sensors adopted in UniFi Protect,
including values the official UniFi Protect integration does not (yet) provide.
The main use case is the **UP-AirQuality** (CO₂, AQI, VOC/TVOC, NOx, particulate
matter, vape index).

> This project is not affiliated with Ubiquiti Inc. UniFi is a trademark of Ubiquiti Inc.

## Supported devices

Every device listed in UniFi Protect under **Sensors** is supported, for example:

- **UP-AirQuality** (air quality sensor)
- UniFi Protect contact sensors (doors, windows)
- motion sensors, including glass break detection
- environmental sensors (temperature, humidity, light) and leak sensors
- smoke and CO alarms

New sensor models work without an update as long as Protect reports their readings in
the usual format (see *Features*).

**Not supported:** cameras, doorbells, chimes, lights, locks and viewers. Use the
official [UniFi Protect integration](https://www.home-assistant.io/integrations/unifiprotect/)
for those. Both integrations can be used side by side.

## Features

One device is created per sensor. Entities are detected **automatically** from
the data the console provides:

| Console data | Home Assistant entities |
|---|---|
| `stats.*` | Temperature, humidity, illuminance |
| `airQuality.*` | AQI, CO₂, VOC, TVOC, NOx, vape index, PM1 / PM2.5 / PM4 / PM10, temperature, humidity |
| `batteryStatus` | Battery (%), battery low |
| `isOpened` / `isMotionDetected` | Contact (door/window), motion |
| `…DetectedAt` / `…TriggeredAt` | Leak, tamper, smoke, CO, glass break, alarm, … |
| `bluetoothConnectionState.signalStrength` | Signal strength (disabled by default) |
| `airQuality.*` (status of all readings) | **Air quality** traffic light: good / moderate / poor |

- Values that are `null` are not created. They appear on their own as soon as
  the sensor reports a value.
- Unknown new readings get a generic sensor, so new devices provide at least raw
  values without an update.
- Ubiquiti's status (`safe`, `neutral`, `high`, …) is available as the `status`
  attribute on every reading. For detections, the time is in the `since` attribute.
- **New sensors** you add in UniFi Protect appear automatically within seconds.
  You get a notification with a link to the device, so you can assign an area right away.
- **Removed sensors**: a repair notice tells you, and the old device can then be deleted
  in Home Assistant (it is never deleted automatically, so a short console outage
  cannot cost you names and areas).
- The **air quality** sensor sums up Ubiquiti's own rating of all readings
  (AQI, CO₂, VOC, NOx, particulate matter): the worst value decides. The attribute
  `cause` shows which reading is responsible.
- The user interface and all entity names are available in English and German
  (depending on your Home Assistant language).
- A ready-made **dashboard card** for air quality (see below).

## Requirements

- Home Assistant **2024.12** or newer. The integration's own icon is shown from **2026.3** onwards.
- A UniFi console running UniFi Protect, with sensors adopted
- A **local** UniFi OS user **without 2FA**:
  UniFi OS → *Admins & Users* → *Create New Admin* → *Restrict to Local Access Only*,
  role for Protect: *View Only*

## Installation

### Via HACS (recommended)

1. Open HACS → ⋮ → **Custom repositories**
2. Add the repository `https://github.com/noco242/ha-protect-sensor-bridge` with type **Integration**
3. Search for **Sensor Bridge for UniFi Protect** and download it
4. Restart Home Assistant

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=noco242&repository=ha-protect-sensor-bridge&category=integration)

### Manual

Copy the folder `custom_components/protect_sensor_bridge` to
`<config>/custom_components/` and restart Home Assistant.

## Setup

Usually Home Assistant **finds your console on its own** and shows it under
*Settings → Devices & services* as *Discovered*. Just click **Add**.
Otherwise: *Settings → Devices & services → Add integration → **Sensor Bridge for UniFi Protect***,
or use this button:

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=protect_sensor_bridge)

If the official UniFi Protect or UniFi Network integration is already set up, the
address is filled in for you.

A wizard guides you through setup in three steps and checks every input right away:

1. **Find the console**: enter the IP address, e.g. `192.168.1.1`. An address
   copied from the browser such as `https://192.168.1.1/protect/dashboard` is
   cleaned up automatically; a different port can be given as `192.168.1.1:8443`.
2. **Sign in**: with a **local user** without two-factor authentication
   (UniFi OS → *Admins & Users* → *Create New Admin* → *Restrict to Local Access Only*,
   at least *View Only* for Protect).
3. **Done**: the wizard lists all sensors found and asks for the polling interval
   (default 5 s, minimum 5 s, can be changed later under *Configure*).

If something goes wrong, the wizard names the exact cause, for example: address
not reachable, not a UniFi console, cloud address instead of IP, wrong password,
2FA enabled, no permission for Protect, or Protect not installed.

### Change address or user later

If the IP of your console changes or you want to use another user:
*Settings → Devices & services → Sensor Bridge for UniFi Protect → ⋮ → **Reconfigure***.
All devices, entities, names and areas are kept. Leave the password empty to keep the current one.

### Setup parameters

| Field | Description |
|---|---|
| Address | IP address or host name of the UniFi console, optionally with port (`192.168.1.1:8443`) |
| Username | Local UniFi OS user (no UI.com account, no 2FA) |
| Password | Password of this user. It is only stored in Home Assistant. |

### Options

*Settings → Devices & services → Sensor Bridge for UniFi Protect → **Configure***

| Option | Default | Range | Description |
|---|---|---|---|
| Polling interval | 5 s | 5 – 3600 s | How often the console is asked for new values |

## Data updates

The integration asks the console for all sensors at the polling interval (default every
5 seconds), all in a single request. A changed door contact or a detected leak therefore
shows up in Home Assistant after at most one interval.

If the console cannot be reached, all entities become *unavailable* and a single entry is
written to the log; another one follows when the console is back. A changed password
starts the re-authentication dialog automatically.

## Repair notices

The integration reports problems under *Settings → **Repairs*** with a short
explanation of what to do. The notices disappear on their own once the problem is solved:

- a sensor has been offline for more than 30 minutes
- the battery of a sensor is low (10 % or less, or reported as low by Protect)
- the console returns data in an unexpected format (e.g. after a Protect update)
- a sensor was removed from UniFi Protect (with a link to delete the old device)

## Ready-made automations (blueprints)

Import with one click, then pick your sensors and your phone:

| Blueprint | What it does | |
|---|---|---|
| CO₂ too high – time to ventilate | Notification when CO₂ stays above a threshold (default 1000 ppm), optionally when the air is good again | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/co2_ventilate.yaml) |
| Water, smoke or CO alarm | Urgent notification (critical alert on iPhone, alarm channel on Android) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/alarm_leak_smoke.yaml) |
| Door or window open too long | Notification when a door or window stays open (default 10 minutes), optional reminders; removed from the phone when closed | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/door_open_too_long.yaml) |
| Battery low reminder | Reminder when a sensor battery drops below a threshold (default 15 %) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/battery_low.yaml) |

The blueprints need the Home Assistant Companion app on your phone.

## Dashboard card for air quality

<img src="docs/dashboard_air_quality_en.png" alt="Dashboard card: air quality, ventilation hint, CO₂ gauge, readings and 24-hour history" width="360">

A ready-made card for the UP-AirQuality, built from Home Assistant's own cards only
(nothing to install): air quality traffic light, a *Time to ventilate* hint that only
appears when the air is poor (with the cause), a CO₂ gauge (green below 1000 ppm,
yellow up to 1400 ppm, red above), PM2.5, VOC index, temperature, humidity and a
24-hour history.

1. Open your dashboard → ✏️ **Edit** → **Add card** → **Manual**.
2. Paste the YAML below (also in [`examples/dashboard_air_quality.en.yaml`](examples/dashboard_air_quality.en.yaml)).
3. The example belongs to a sensor named **Office**. If yours has a different name,
   replace every `sensor.office_` with the start of your entity IDs (shown on the device
   page), e.g. `sensor.bedroom_`.

<details>
<summary>Show YAML</summary>

```yaml
type: vertical-stack
cards:
  - type: heading
    heading: Office air quality
    icon: mdi:air-filter
  - type: tile
    entity: sensor.office_air_quality
    name: Air quality
  - type: conditional
    conditions:
      - condition: state
        entity: sensor.office_air_quality
        state: poor
    card:
      type: markdown
      content: >-
        ### 🪟 Time to ventilate

        The air is poor. The main cause right now is
        **{{ {'co2': 'CO₂', 'aqi': 'the air quality index', 'voc': 'VOC', 'tvoc': 'TVOC',
        'nox': 'NOx', 'vape': 'vapour (vape)'}.get(state_attr('sensor.office_air_quality', 'cause'),
        'particulate matter') }}**.
  - type: gauge
    entity: sensor.office_co2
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
        entity: sensor.office_pm2_5
        name: PM2.5
      - type: tile
        entity: sensor.office_voc_index
        name: VOC index
      - type: tile
        entity: sensor.office_temperature
        name: Temperature
      - type: tile
        entity: sensor.office_humidity
        name: Humidity
  - type: history-graph
    title: History (24 hours)
    hours_to_show: 24
    entities:
      - entity: sensor.office_co2
        name: CO₂
      - entity: sensor.office_pm2_5
        name: PM2.5
```

</details>

## Use cases and examples

- **Ventilate in time**: get a reminder when CO₂ in the office or bedroom is too high.
- **Water damage**: an urgent alarm on the phone as soon as a leak sensor reports water.
- **Air purifier or fan**: switch it on automatically when the air quality turns *poor*.
- **Windows open**: pause the heating while a window contact is open.

Example: switch on an air purifier while the air quality is poor.

```yaml
automation:
  - alias: "Air purifier on when the air is poor"
    triggers:
      - trigger: state
        entity_id: sensor.office_air_quality   # the "Air quality" sensor of your device
        to: "poor"
        for: "00:05:00"
    actions:
      - action: fan.turn_on
        target:
          entity_id: fan.air_purifier
```

The entity ID depends on the name of your sensor; you can find it on the device page.

## How it works

The integration signs in to the console the same way the web interface does
(`/api/auth/login`) and regularly polls `/proxy/protect/api/sensors`. Everything
runs locally, without the cloud. The official *Integration API* with an API key
is not used because it does not return, for example, the `airQuality` object of
the UP-AirQuality.

## Known limitations

- The integration uses the **unofficial** interface of the UniFi Protect web interface.
  It is not documented and may change with Protect updates. Early access versions of
  Protect are not specifically supported. If the format changes, a repair notice tells you.
- Values are **polled**, not pushed: changes appear after at most one polling interval
  (default 5 s).
- Only **local** UniFi OS users without two-factor authentication can sign in.
  UI.com cloud accounts do not work.
- If the IP address of the console changes, enter the new address via **Reconfigure**.
  It is not taken over automatically.
- Sensors removed from UniFi Protect are not deleted automatically (see *Repair notices*).

## Troubleshooting

- *Sensor missing or detected incorrectly*: integration → ⋮ → **Download diagnostics**
  (or the same on a single device) and attach the file to an
  [issue](https://github.com/noco242/ha-protect-sensor-bridge/issues). The file contains
  the raw sensor data, the entities created from it, open repair notices and the last
  error. Username, password, the console address and MAC addresses are removed.
- *All entities unavailable*: check that the console is reachable from Home Assistant
  and that the address is still correct (**Reconfigure**).
- *Login fails after it worked before*: the password was changed or 2FA was enabled
  for the user. Home Assistant asks you to sign in again.
- Test without Home Assistant:
  ```bash
  pip install aiohttp
  python tools/test_verbindung.py
  ```
  The script lists all sensors and saves the raw data to `sensoren.json`.

## Removing the integration

1. *Settings → Devices & services → Sensor Bridge for UniFi Protect → ⋮ → **Delete***.
   All devices and entities of the integration are removed.
2. If installed via HACS: HACS → Sensor Bridge for UniFi Protect → ⋮ → **Remove**,
   then restart Home Assistant.
3. Optional: delete the local user you created for Home Assistant in UniFi OS.

## Quality

Custom integrations are not graded by Home Assistant. Measured against the official
[Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/),
this integration fulfils all **Bronze** and **Silver** rules, 20 of 21 **Gold** rules and
all **Platinum** rules (see [`quality_scale.yaml`](custom_components/protect_sensor_bridge/quality_scale.yaml)).
Not yet done: following a changed console IP automatically.

Every change is checked automatically with the HACS and Home Assistant validators, with
strict type checking (mypy) and with the tests (at least 95 % test coverage).

## Development

```bash
pip install -r requirements_test.txt
mypy
pytest tests --cov=custom_components.protect_sensor_bridge
```

Releases: set the version in `manifest.json`, add a section to `CHANGELOG.md`, then push a
tag such as `v0.6.0`. GitHub creates the release (needed by HACS) automatically.

## Help and contributing

- Found a bug or have an idea? Open an [issue](https://github.com/noco242/ha-protect-sensor-bridge/issues/new/choose)
  – the form tells you what is needed. Please attach the diagnostics file.
- Security problem? Please report it privately, see [SECURITY.md](SECURITY.md).
- Want to help with code or a new sensor model? See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
