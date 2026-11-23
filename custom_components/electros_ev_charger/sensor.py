"""Sensor entities for ElectroS EV chargers."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ElectroSConfigEntry
from .const import DOMAIN, STATUS_KEYS
from .coordinator import ElectroSCoordinator, websocket_url


@dataclass(frozen=True, kw_only=True)
class ElectroSSensorDescription(SensorEntityDescription):
    """Sensor description with all attributes supplied by Home Assistant."""


DESCRIPTIONS = (
    ElectroSSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[*STATUS_KEYS.values(), "unknown"],
        state_class=None,
    ),
    ElectroSSensorDescription(
        key="grid_voltage",
        translation_key="grid_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ElectroSSensorDescription(
        key="actual_current",
        translation_key="actual_current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ElectroSSensorDescription(
        key="configured_current",
        translation_key="configured_current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ElectroSSensorDescription(
        key="max_current",
        translation_key="max_current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ElectroSSensorDescription(
        key="power_kw",
        translation_key="power_kw",
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    # Field 11 reset/session semantics are unknown. Do not opt into statistics
    # or Energy Dashboard until the firmware behavior is confirmed.
    ElectroSSensorDescription(
        key="energy_kwh",
        translation_key="energy_kwh",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=None,
    ),
    ElectroSSensorDescription(
        key="energy_this_month",
        translation_key="energy_this_month",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
    ),
    ElectroSSensorDescription(
        key="max_grid_voltage",
        translation_key="max_grid_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ElectroSSensorDescription(
        key="min_grid_voltage",
        translation_key="min_grid_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ElectroSSensorDescription(
        key="average_grid_voltage",
        translation_key="average_grid_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ElectroSSensorDescription(
        key="max_neutral_voltage",
        translation_key="max_neutral_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ElectroSSensorDescription(
        key="min_neutral_voltage",
        translation_key="min_neutral_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ElectroSSensorDescription(
        key="average_neutral_voltage",
        translation_key="average_neutral_voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ElectroSConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up charger sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        ElectroSSensor(coordinator, entry, description) for description in DESCRIPTIONS
    )


class ElectroSSensor(CoordinatorEntity[ElectroSCoordinator], SensorEntity):
    """A read-only sensor backed by the latest safe parsed frame."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ElectroSCoordinator,
        entry: ConfigEntry,
        description: ElectroSSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._key = description.key
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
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
        """Mark every entity unavailable until a valid frame is received."""
        if not super().available or self.coordinator.data is None:
            return False
        return not (
            self._key == "energy_this_month"
            and self.coordinator.data.energy_this_month_kwh is None
        )

    @property
    def last_reset(self):
        """Return the stable device-month boundary for Energy statistics."""
        if self._key == "energy_this_month":
            return self.coordinator.energy_last_reset
        return None

    @property
    def native_value(self):
        """Return a single allow-listed parsed value."""
        if self.coordinator.data is None:
            return None
        if self._key == "status":
            return self.coordinator.data.status_key
        if self._key == "energy_this_month":
            return self.coordinator.data.energy_this_month_kwh
        return getattr(self.coordinator.data, self._key)
