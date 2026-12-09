# Contributing

Thanks for helping improve ElectroS EV Charger. The project is a single Home Assistant custom integration in `custom_components/electros_ev_charger/`; it has no cloud or broker dependencies.

## Development setup

Use Python 3.13 and a virtual environment:

```sh
python -m venv .venv
# Activate the virtual environment for your shell
python -m pip install -r requirements_test.txt
python -m pytest
ruff check .
ruff format --check .
```

GitHub Actions also runs Hassfest and the HACS integration validator. The package tests use the Home Assistant version pinned in `requirements_test.txt`.

## Code and protocol changes

- Keep frame parsing in `protocol.py` as pure, deterministic code.
- Treat fields outside the allow-list as sensitive. Never print/log a raw frame, credentials, or transport exception text.
- Keep device writes narrowly scoped and backed by the charger's own local UI protocol. Start/stop is supported; changes to current limits, schedules, hardware maximums, or protection settings require a separately approved, safety-reviewed change.
- Preserve existing entity unique IDs. A sensor key rename can orphan an existing user's entity and history.
- Do not mark a counter `total` or `total_increasing` until its reset/monotonic behavior is confirmed on the real device.
- Add fixtures that contain fake/sanitized secrets for regression tests. Never add a real diagnostic capture without removing credentials, identifiers, and server details.
- Keep `translations/en.json` complete and update `translations/uk.json` for all new user-visible text.

## Pull requests

Include the Home Assistant Core version and charger firmware used for live checks. Say explicitly when a protocol interpretation is inferred from the supplied sample rather than confirmed on hardware. Do not claim HACS, Marketplace, or GitHub Actions validation passed unless the corresponding validator actually ran.
