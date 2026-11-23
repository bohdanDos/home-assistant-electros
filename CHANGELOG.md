# Changelog

Notable changes are documented here. This project follows Semantic Versioning; release tags and manifest versions are updated only when a release is approved.

## Unreleased

### Added

- Read-only sensor for the device-reported energy counter for the current month.
- English and Ukrainian entity/device translations.
- Integration icon, high-resolution icon, light/dark horizontal logos, SVG source, and native dashboard examples.
- GitHub workflows for tests, Ruff, Hassfest, and HACS repository validation.

### Changed

- Voltage min/max/average entities are diagnostic and disabled by default.
- Session and month energy behavior remains explicitly non-cumulative until verified on hardware.

### Not changed

- WebSocket control commands remain out of scope; only the required `OK` acknowledgement is sent.
- Current manifest version remains `0.1.0` pending release approval.
