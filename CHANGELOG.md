# Changelog

## 0.4.0

- **Reconfigure**: change the console address or user without removing the integration.
  Devices, entities, names and areas are kept.
- **Translated entity names**: all sensors are named in the Home Assistant language
  (English and German included).
- **Repair notices** under *Settings → Repairs*: sensor offline for more than 30 minutes,
  battery low, unexpected data from the console.
- The attribute `seit` of detection sensors is now called `since` (shown as “Seit” in German).

## 0.3.0

- New step-by-step setup wizard with clear error messages
  (address cleanup, cloud address, 2FA, missing Protect permission, Protect not installed, …).
- Polling interval: default and minimum 5 seconds.
- English README (`README.md`), German README (`README.de.md`).

## 0.2.0

- First public version: all UniFi Protect sensors incl. UP-AirQuality.
