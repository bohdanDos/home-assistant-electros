"""Regression test through Home Assistant's actual sensor entity platform."""

import logging
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import EntityPlatform

import custom_components.electros_ev_charger.coordinator as coordinator_module
from custom_components.electros_ev_charger.coordinator import ElectroSCoordinator
from custom_components.electros_ev_charger.protocol import parse_frame
from custom_components.electros_ev_charger.sensor import (
    DESCRIPTIONS,
    async_setup_entry,
)


@pytest.mark.asyncio
async def test_all_sensors_register_on_home_assistant_platform(
    tmp_path, monkeypatch
) -> None:
    """HA's platform add path must accept every sensor description."""
    hass = HomeAssistant(str(tmp_path))
    await er.async_load(hass)
    platform = EntityPlatform(
        hass=hass,
        logger=logging.getLogger(__name__),
        domain=SENSOR_DOMAIN,
        platform_name="electros_ev_charger",
        platform=None,
        scan_interval=timedelta(minutes=10),
        entity_namespace=None,
    )
    entry = SimpleNamespace(
        entry_id="charger_test",
        data={"host": "charger.local"},
        options={},
        runtime_data=None,
    )
    monkeypatch.setattr(
        coordinator_module, "async_get_clientsession", lambda _hass: object()
    )
    coordinator = ElectroSCoordinator(hass, None, "charger.local")
    entry.runtime_data = coordinator
    fixture = (Path(__file__).parent / "fixtures" / "sample_frame.txt").read_text(
        encoding="utf-8"
    )
    data = parse_frame(fixture)
    assert data is not None
    coordinator.async_set_updated_data(coordinator._validate_monthly_energy(data))
    added = None

    def add_entities(entities) -> None:
        nonlocal added
        added = hass.async_create_task(
            platform.async_add_entities(entities), "test sensor platform add"
        )

    await async_setup_entry(hass, entry, add_entities)  # type: ignore[arg-type]
    assert added is not None
    await added

    registry_entities = tuple(er.async_get(hass).entities.values())
    assert len(DESCRIPTIONS) == len(registry_entities) == 14
    assert {entity.unique_id for entity in registry_entities} == {
        f"{entry.entry_id}_{description.key}" for description in DESCRIPTIONS
    }
    assert len(platform.entities) == 8
    assert all(entity.available for entity in platform.entities.values())

    energy = next(
        entity
        for entity in platform.entities.values()
        if entity.entity_description.key == "energy_this_month"
    )
    power = next(
        entity
        for entity in platform.entities.values()
        if entity.entity_description.key == "power_kw"
    )
    energy_state = hass.states.get(energy.entity_id)
    power_state = hass.states.get(power.entity_id)
    assert energy.native_value == 27.343
    assert energy.last_reset is not None
    assert energy_state is not None
    assert energy_state.attributes["device_class"] == "energy"
    assert energy_state.attributes["state_class"] == "total"
    assert energy_state.attributes["unit_of_measurement"] == "kWh"
    assert energy_state.attributes["last_reset"] == energy.last_reset.isoformat()
    assert power_state is not None
    assert power_state.attributes["device_class"] == "power"
    assert power_state.attributes["state_class"] == "measurement"
    assert power_state.attributes["unit_of_measurement"] == "kW"

    invalid_fields = fixture.splitlines()
    invalid_fields[31] = "11 1000 2000"
    invalid_frame = parse_frame("\n".join(invalid_fields))
    assert invalid_frame is not None
    coordinator.async_set_updated_data(
        coordinator._validate_monthly_energy(invalid_frame)
    )
    await hass.async_block_till_done()
    assert not energy.available
    assert power.available

    await coordinator.async_shutdown()
    await hass.async_stop(force=True)
