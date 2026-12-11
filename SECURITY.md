# Security

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Report them privately via
[GitHub security advisories](https://github.com/noco242/ha-protect-sensor-bridge/security/advisories/new).
You will get an answer within a few days. English or German is fine.

## Supported versions

Only the latest release gets fixes. Please update before reporting.

## How the integration handles your data

- The username and password of the local UniFi account are stored only in your Home
  Assistant, like in every other integration. They are sent only to your own console.
- The integration talks only to your console in your local network. It does not contact
  any other server.
- Diagnostics files hide the address of the console, the username, the password and the
  MAC and IP addresses of your devices.
- We recommend a separate local UniFi account with view-only rights for Protect
  (see the README).
