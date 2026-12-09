"""Charging control for ElectroS EV chargers."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ElectroSConfigEntry
from .const import CHARGING_CURRENTS, DOMAIN
from .coordinator import ElectroSCoordinator, websocket_url

DESCRIPTION = SwitchEntityDescription(
    key="charging_enabled",
    translation_key="charging_enabled",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ElectroSConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the charger control switch."""
    async_add_entities((ElectroSChargingSwitch(entry.runtime_data, entry),))


class ElectroSChargingSwitch(CoordinatorEntity[ElectroSCoordinator], SwitchEntity):
    """Allow or prohibit charging using the charger's native commands."""

    _attr_has_entity_name = True
    entity_description = DESCRIPTION

    def __init__(self, coordinator: ElectroSCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{DESCRIPTION.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            translation_key="charger",
            manufacturer="ElectroS",
            model="WiFi EV Charger",
            configuration_url=websocket_url(
                entry.options.get("host", entry.data["host"])
            )
            .replace("ws://", "http://")
            .removesuffix("/ws"),
        )

    @property
    def available(self) -> bool:
        """Expose control only while status and current are known."""
        data = self.coordinator.data
        return (
            super().available
            and data is not None
            and data.status_code is not None
            and data.configured_current in CHARGING_CURRENTS
        )

    @property
    def is_on(self) -> bool | None:
        """Report whether charging is allowed by the charger."""
        data = self.coordinator.data
        if data is None or data.status_code is None:
            return None
        return data.status_code != 4

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Allow charging at the charger-reported configured current."""
        await self.coordinator.async_set_charging_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Prohibit charging."""
        await self.coordinator.async_set_charging_enabled(False)
