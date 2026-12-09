# Public repository and release checklist

The public repository `bohdanDos/home-assistant-electros` exists. No catalog entry, tag, or GitHub release has been created yet.

## Before making the repository public

- [ ] Set the repository description to: **Local Home Assistant integration for ElectroS WiFi EV chargers with real-time monitoring and charging control over WebSocket.**
- [ ] Add a maintainer to `manifest.json` `codeowners` and GitHub `CODEOWNERS` (do not guess a GitHub username).
- [ ] Add repository topics: `home-assistant`, `home-assistant-integration`, `hacs`, `electros`, `ev-charger`, `electric-vehicle`, `websocket`, `energy-monitoring`, `smart-home`.
- [ ] Enable GitHub Issues. Confirm the issue tracker URL in the manifest resolves.
- [ ] Review issue templates, license, README screenshots, dashboard examples, and branding in GitHub's rendered view.
- [ ] Confirm no credentials, real charger IPs, `.venv`, caches, private captures, or HA storage files are included in the published repository.
- [ ] Run `pytest`, `ruff check .`, `ruff format --check .`, Hassfest, and the HACS action on the public repository. Inspect the actual run results.
- [ ] Review any HACS/Marketplace catalog requirements for the then-current Home Assistant version and submit the repository through the supported catalog process.

## Version and release

- [ ] Confirm field 31 month indexing (including December → January) and field 11 reset behavior with the live charger.
- [ ] Confirm active charging values and review recorder/long-term statistics on Home Assistant OS.
- [ ] Decide whether field 32 history can be parsed safely.
- [ ] Review the generated release notes, then set the same approved version in `manifest.json` and the GitHub release tag.
- [ ] Create/publish a release only after explicit maintainer approval.

## Recommended next version

Recommend **0.2.0** after the monthly energy entity, localization, and release preparation have passed the release checks. Keep the manifest at `0.1.0` until the release owner approves that version and the validation evidence is complete.
