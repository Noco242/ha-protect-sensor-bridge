# Sensor Bridge for UniFi Protect

🇬🇧 **English** · 🇩🇪 [Deutsch](README.de.md)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml/badge.svg)](https://github.com/noco242/ha-protect-sensor-bridge/actions/workflows/validate.yml)

Home Assistant integration that reads **all** sensors adopted in UniFi Protect,
including values the official UniFi Protect integration does not (yet) provide.
The main use case is the **UP-AirQuality** (CO₂, AQI, VOC/TVOC, NOx, particulate
matter, vape index).

> This project is not affiliated with Ubiquiti Inc. UniFi is a trademark of Ubiquiti Inc.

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
Otherwise: *Settings → Devices & services → Add integration → **Sensor Bridge for UniFi Protect***.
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
| Battery low reminder | Reminder when a sensor battery drops below a threshold (default 15 %) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/noco242/ha-protect-sensor-bridge/blob/main/blueprints/automation/protect_sensor_bridge/battery_low.yaml) |

The blueprints need the Home Assistant Companion app on your phone.

## How it works

The integration signs in to the console the same way the web interface does
(`/api/auth/login`) and regularly polls `/proxy/protect/api/sensors`. Everything
runs locally, without the cloud. The official *Integration API* with an API key
is not used because it does not return, for example, the `airQuality` object of
the UP-AirQuality.

**Note:** This interface is not officially documented and may change with
Protect updates. Early access versions of Protect are not specifically supported.

## Troubleshooting

- *Sensor missing or detected incorrectly*: integration → ⋮ → **Download diagnostics**
  and attach the file to an issue. Passwords and MAC addresses are removed.
- Test without Home Assistant:
  ```bash
  pip install aiohttp
  python tools/test_verbindung.py
  ```
  The script lists all sensors and saves the raw data to `sensoren.json`.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest tests
```

## License

[MIT](LICENSE)
