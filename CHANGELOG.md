# Changelog

Notable changes are documented here. This project follows Semantic Versioning; release tags and manifest versions are updated only when a release is approved.

## Unreleased

### Added

- Charging enable/disable switch using the firmware's native local WebSocket commands.
- Read-only sensor for the device-reported energy counter for the current month.
- English and Ukrainian entity/device translations.
- Integration icon, high-resolution icon, light/dark horizontal logos, SVG source in `docs/`, and native dashboard examples.
- GitHub workflows for tests, Ruff, Hassfest, and HACS repository validation.

### Changed

- Voltage min/max/average entities are diagnostic and disabled by default.
- Session and month energy behavior remains explicitly non-cumulative until verified on hardware.

### Not changed

- Current limits, schedules, hardware maximums, and protection settings remain read-only.
- Current manifest version remains `0.1.0` pending release approval.
