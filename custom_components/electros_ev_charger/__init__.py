"""ElectroS EV Charger integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import ElectroSCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SWITCH]

ElectroSConfigEntry = ConfigEntry[ElectroSCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: ElectroSConfigEntry) -> bool:
    """Set up a charger and start its push connection."""
    host = entry.options.get("host", entry.data["host"])
    coordinator = ElectroSCoordinator(hass, entry, host)
    entry.runtime_data = coordinator
    await coordinator.async_start()
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await coordinator.async_stop()
        del entry.runtime_data
        raise
    entry.async_on_unload(coordinator.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload after options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a charger and close its socket cleanly."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_stop()
    return True
