# ElectroS EV Charger

An unofficial, open-source Home Assistant custom integration for local ElectroS WiFi EV chargers. It reads live telemetry over the charger's WebSocket at `ws://<host>/ws`; it needs no cloud account, MQTT broker, or separate service.

> This project is community-made and is not affiliated with, endorsed by, or supported by ElectroS or the Home Assistant project. It does not reproduce either organization's logo or branding.

## Features

- UI setup with a charger IP address or hostname; supports multiple chargers.
- Live status, voltage, current, power, session energy, and current-month energy.
- Charging enable/disable switch using the charger's native local commands.
- Optional voltage statistics are available as disabled-by-default diagnostic entities.
- Reconnects after disconnects and marks entities unavailable until telemetry returns.
- Keeps current limits and protection settings read-only.
- English and Ukrainian Home Assistant UI translations.

## Requirements and support

- Home Assistant Core **2026.2.3 or newer** (the minimum currently declared in `hacs.json`).
- ElectroS WiFi EV Charger; firmware **1.1.8** has been tested with idle telemetry.
- Home Assistant must be able to reach the charger on the local network.

Charging telemetry, monthly-index behavior over a year boundary, and meter reset behavior still need live validation. The UI branding shipped in this repository is loaded locally by Home Assistant 2026.3 and newer; earlier versions can still load the integration but do not read its local `brand/` assets.

## Screenshots

### Device overview and live sensors

![ElectroS EV Charger device overview and live sensor values in Home Assistant](docs/screenshots/device-overview.png)

### Voltage diagnostics

<img src="docs/screenshots/diagnostics.png" alt="ElectroS EV Charger voltage diagnostics in Home Assistant" width="600">

See [dashboard examples](docs/dashboard.md) for ready-to-copy Home Assistant cards.

## Installation

### Home Assistant Marketplace (2026.11 and newer)

The built-in Marketplace replaces HACS in Home Assistant 2026.11. This project is not yet in the public catalog. After its repository is public, add it from **Settings → Marketplace → Add from link** using `https://github.com/bohdanDos/home-assistant-electros`, then install the Integration repository.

### HACS on earlier Home Assistant versions

In HACS, add the public GitHub repository as a custom repository with category **Integration**, install it, and restart Home Assistant. Use `https://github.com/bohdanDos/home-assistant-electros`. HACS/Marketplace catalog listing requires a public repository and catalog submission; catalog submission has not happened.

### Manual installation

Copy the source files and the `brand/` and `translations/` folders from `custom_components/electros_ev_charger` into the same path under `<HA config>/custom_components/`; omit `__pycache__` and `.pyc` files. Restart Home Assistant and add **ElectroS EV Charger** from **Settings → Devices & services → Add integration**. Future code updates require a Home Assistant restart.

### Configuration

1. Add **ElectroS EV Charger** from the integration picker.
2. Enter the charger's local IPv4/IPv6 address or hostname (a port may be included).
3. Home Assistant validates the local WebSocket connection and creates a device.

No YAML setup is required. The host can be changed later in the integration's options.

## Entities

The integration creates 14 sensor entities and one charging switch per charger. Existing sensor unique IDs are retained. Six optional voltage-statistic sensors are diagnostic entities and disabled by default; enable them in the device's entity settings if needed.

| Sensor | Unit | Meaning |
| --- | --- | --- |
| Charging status | — | Device status mapped to localized text |
| Grid voltage | V | Live grid voltage |
| Actual current | A | Live current, raw field divided by 10 |
| Configured current | A | Configured charging current |
| Maximum allowed current | A | Charger-reported maximum |
| Power | kW | Live power, raw field divided by 10,000 |
| Session energy | kWh | Field 11, presented as received; reset/session behavior is unknown |
| Energy Consumption | kWh | The monthly counter selected by the device's field 31 month index |
| Maximum/minimum/average grid voltage | V | Optional diagnostic statistics |
| Maximum/minimum/average neutral voltage | V | Optional diagnostic statistics |

### Charging control

The **Charging** switch allows or prohibits charging. Turning it off sends the firmware's native `stop` command. Turning it on sends the native `start` command with the charging current already reported by the charger; it does not change the configured or hardware maximum current. The switch becomes unavailable when the WebSocket is disconnected or the charger has not reported a valid status/current yet.

## Energy Dashboard Integration

In **Settings → Dashboards → Energy → Individual devices**, select **ElectroS Energy Consumption** for energy. You can optionally select **ElectroS Power** for power. Both entities belong to the same charger device. Do not also add an Integral helper made from this power sensor to the same Energy Dashboard device; that would count the same charging twice.

Energy uses the charger's native field 31 monthly meter. Its Wh counter is converted to kWh. The integration keeps the existing sensor identity and reports the known month boundary with Home Assistant's `total` state class and `last_reset`, so a new month's reading starts a new statistics cycle even if Home Assistant missed the instant when the counter reset. Home Assistant retains long-term statistics across these monthly cycles; this is not represented as lifetime device energy. The sensor becomes unavailable when the month index or selected counter is absent, malformed, decreases unexpectedly during the same month, or rises faster than its configured-current/voltage bounds allow. The integration does not substitute zero for invalid readings or locally add samples together.

The charger reports its current monthly counter after a restart or reconnection, so missed WebSocket samples are not reconstructed from power and do not create a second counter. The first valid value after adding the integration establishes the initial statistics baseline: earlier consumption in that month is not backfilled. Field 32 charging-history records are not imported. Field 11 remains a separate session-energy reading and is not an Energy Dashboard source.

Counter retention through charger reboot and the device's exact month boundary/timezone have not been independently verified on a live charging session. A same-month counter decrease is treated as invalid data until the reading catches up or a new month starts. The first reading after a Home Assistant restart has no in-memory prior sample for the short-interval spike check; the native value and monthly index are still validated. Check the meter against the charger after installation and after the first month change.

Voltage, current, and power measurements use Home Assistant `measurement` state classes. Session energy has no state class because its reset semantics are unverified. Current-month energy uses the charger's native monthly reset with Home Assistant's `total` state class and explicit `last_reset`; no lifetime total is synthesized, persisted, or backfilled.

The monthly selector treats the device's month index as 1–12 and selects counter `index - 1`. This matches the supplied sample (index 11 selects November's 27.343 kWh counter); confirm the convention against a live January/December transition. Missing or malformed monthly payloads produce an unknown monthly sensor state rather than a guessed value.

For Energy Dashboard, go to **Energy → Individual devices** and select the live power sensor; Home Assistant can create an **Integral** helper and use its kWh output. Alternatively, create the Integral helper first. It persists across Home Assistant restarts, but integrates only received samples, so disconnects/outages can undercount. If you add a Utility Meter downstream, select only one of that meter or the Integral output for this charger in Energy Dashboard. Do not also add the device's session/month counters: that would double-count the same consumption. See [dashboard and helper examples](docs/dashboard.md).

## History and dashboards

Home Assistant Recorder stores state history for the live power and voltage measurement entities; their `measurement` state classes allow native long-term measurement statistics. The device's monthly counters are exposed through one current-month entity, not twelve entities. Field 32 charging-history serialization is not sufficiently verified to publish as a sensor or event list. Ready-to-copy native Lovelace cards are in [docs/dashboard.md](docs/dashboard.md); replace entity IDs if you changed them in the registry.

## Security and privacy

Some frame fields may contain Wi-Fi credentials, passwords, server configuration, or identifiers. The parser returns only allow-listed numeric/status data and a bounded timestamp. Raw frames, transport exception text, and credentials are never logged or exposed as entities/diagnostics. The integration sends `OK` after received frames and sends `start`/`stop` only when the Home Assistant charging switch is operated.

## Troubleshooting

- **Cannot add the integration:** verify that Home Assistant and the charger share a reachable LAN and that `ws://<host>/ws` is available.
- **Entities are unavailable:** check charger power/network connectivity and Home Assistant logs for the integration name. Logs intentionally omit frame contents.
- **Voltage statistic entities are missing:** open the device's entity list and enable the diagnostic entities.
- **Energy Dashboard rejects a sensor:** confirm the current-month energy entity is enabled and has received a valid field 31 reading; then reload the integration or restart Home Assistant.
- **Names are not translated:** set the Home Assistant user language to Ukrainian or English, then reload the integration or restart Home Assistant.

## Known limitations

- Only firmware 1.1.8 idle telemetry has been tested on a real charger; active charging telemetry remains to be checked.
- Field 11 reset semantics and field 31's month-index convention are unconfirmed beyond the supplied sample.
- Field 32 history is ignored until its record serialization is verified.
- Control is limited to charging enable/disable. Current limits, schedules, hardware maximums, and protection settings remain read-only.
- Older than Home Assistant 2026.3 does not load local custom-integration brand images.

## Roadmap

- Validate charging/session telemetry and month/year transitions on the device.
- Publish verified charging history in a safe, useful form if the wire format allows it.
- Consider a separately reviewed current-selection entity without ever changing the charger's hardware maximum or protection settings automatically.
- Explore solar-surplus charging and automations using the charging switch.

## Development

Python 3.13 is used in CI. Create a virtual environment, install `requirements_test.txt`, then run:

```sh
python -m pytest
ruff check .
ruff format --check .
```

Hassfest and HACS repository validation run in GitHub Actions. See [CHANGELOG.md](CHANGELOG.md) and [release checklist](docs/release-checklist.md).

## License

MIT. See [LICENSE](LICENSE).
