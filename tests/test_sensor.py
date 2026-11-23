"""Entity metadata tests for state/statistics safety."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)

from custom_components.electros_ev_charger.sensor import DESCRIPTIONS


def test_all_descriptions_use_home_assistant_sensor_metadata() -> None:
    """Descriptions must expose the complete HA SensorEntityDescription API."""
    for description in DESCRIPTIONS:
        assert isinstance(description, SensorEntityDescription)
        assert hasattr(description, "suggested_unit_of_measurement")
        assert hasattr(description, "native_unit_of_measurement")
        assert description.key


def test_energy_sensor_does_not_assume_reset_or_monotonic_semantics() -> None:
    energy = next(
        description for description in DESCRIPTIONS if description.key == "energy_kwh"
    )

    assert energy.device_class is SensorDeviceClass.ENERGY
    assert energy.native_unit_of_measurement == UnitOfEnergy.KILO_WATT_HOUR
    assert energy.state_class is None


def test_text_status_has_no_numeric_state_class() -> None:
    status = next(
        description for description in DESCRIPTIONS if description.key == "status"
    )

    assert status.state_class is None
    assert status.device_class is SensorDeviceClass.ENUM
    assert status.translation_key == "status"
    assert status.options is not None
    assert "waiting_for_vehicle" in status.options
    assert "unknown" in status.options


def test_current_month_energy_uses_explicit_period_reset_statistics() -> None:
    monthly = next(
        description
        for description in DESCRIPTIONS
        if description.key == "energy_this_month"
    )

    assert monthly.device_class is SensorDeviceClass.ENERGY
    assert monthly.native_unit_of_measurement == UnitOfEnergy.KILO_WATT_HOUR
    assert monthly.state_class is SensorStateClass.TOTAL


def test_live_measurements_have_matching_units_classes_and_state_classes() -> None:
    by_key = {description.key: description for description in DESCRIPTIONS}

    for key in ("grid_voltage",):
        description = by_key[key]
        assert description.device_class is SensorDeviceClass.VOLTAGE
        assert description.native_unit_of_measurement == UnitOfElectricPotential.VOLT
        assert description.state_class is SensorStateClass.MEASUREMENT

    for key in ("actual_current", "configured_current", "max_current"):
        description = by_key[key]
        assert description.device_class is SensorDeviceClass.CURRENT
        assert description.native_unit_of_measurement == UnitOfElectricCurrent.AMPERE
        assert description.state_class is SensorStateClass.MEASUREMENT

    power = by_key["power_kw"]
    assert power.device_class is SensorDeviceClass.POWER
    assert power.native_unit_of_measurement == UnitOfPower.KILO_WATT
    assert power.state_class is SensorStateClass.MEASUREMENT


def test_voltage_statistics_are_diagnostic_disabled_by_default() -> None:
    for description in DESCRIPTIONS:
        if description.key.endswith("_voltage") and description.key != "grid_voltage":
            assert description.entity_category is EntityCategory.DIAGNOSTIC
            assert not description.entity_registry_enabled_default
            assert description.device_class is SensorDeviceClass.VOLTAGE
            assert (
                description.native_unit_of_measurement == UnitOfElectricPotential.VOLT
            )
            assert description.state_class is SensorStateClass.MEASUREMENT
