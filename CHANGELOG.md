# Changelog

## 0.8.0

- **New blueprint “Door or window open too long”**: notification after a set time,
  optional reminders, and the notification disappears from the phone when it is closed.
- **“Add integration” button** in the README that opens the setup directly in your
  Home Assistant.
- **Bug report and idea forms** on GitHub that ask for everything needed (versions,
  console, diagnostics file).
- **SECURITY.md** (report security problems privately) and **CONTRIBUTING.md**
  (development setup and guidelines), pull request checklist.
- **Dependabot** suggests updates for the test tools and GitHub actions every week.
- Social preview image for shared links (`docs/social_preview.png`).
- Blueprint tests now check every blueprint as a complete automation, exactly like
  Home Assistant does when saving.

## 0.7.0

- **Dashboard card for air quality**: ready-made card from built-in cards only (traffic
  light, ventilation hint with cause, CO₂ gauge, readings, 24-hour history). In the README
  and in `examples/` (English and German).
- **Strict type checking**: the code is checked with mypy in strict mode on every change.
  All Platinum rules of the Integration Quality Scale are now met (Gold: 20 of 21).
- Compatible with the new validation library of Home Assistant 2026 (`probatio`), with a
  fallback for older versions.

## 0.6.0

- **Diagnostics**: the download now also contains the integration version, the state and
  error of the last update, open repair notices and which entities were created from each
  sensor. New: diagnostics for a single device. Username, password, console address and
  MAC addresses are removed, also inside error messages.
- **Logo**: wide logo for the integration page (light and dark), in addition to the icon.
- **Error messages** of the integration are translated (English and German).
- **Quality**: self-assessment against the Home Assistant Integration Quality Scale
  (`quality_scale.yaml`): Bronze and Silver complete, Gold 20 of 21 rules.
- **Automatic checks on GitHub**: tests (at least 95 % coverage) in addition to the HACS
  and Home Assistant validators. Pushing a version tag creates the GitHub release
  automatically.
- Tests now cover the whole integration including the API client (100 % coverage).
- Documentation: supported devices, options, data updates, examples, known limitations,
  removal.

## 0.5.0

- **Automatic discovery**: Home Assistant finds UniFi consoles with Protect on its own
  (DHCP and SSDP, only real consoles with Protect are reported). If the official UniFi
  Protect or UniFi Network integration is set up, its address is pre-filled.
- **Air quality traffic light** (good / moderate / poor) for air quality sensors, with
  the reading responsible as attribute `cause`.
- **New sensors**: notification with a link to the device to assign an area.
- **Removed sensors**: repair notice; the old device can now be deleted.
- **Blueprints**: CO₂ ventilation reminder, water/smoke/CO alarm, battery low reminder.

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
