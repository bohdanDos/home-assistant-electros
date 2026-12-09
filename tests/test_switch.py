"""Charging switch behavior tests."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.electros_ev_charger.protocol import ChargerData
from custom_components.electros_ev_charger.switch import ElectroSChargingSwitch


def _switch(
    status_code: int = 1, configured_current: float | None = 16
) -> tuple[ElectroSChargingSwitch, MagicMock]:
    coordinator = MagicMock()
    coordinator.data = ChargerData(
        configured_current=configured_current, status_code=status_code
    )
    coordinator.last_update_success = True
    coordinator.async_add_listener.return_value = MagicMock()
    coordinator.async_set_charging_enabled = AsyncMock()
    entry = SimpleNamespace(
        entry_id="charger_test",
        data={"host": "charger.local"},
        options={},
    )
    return ElectroSChargingSwitch(coordinator, entry), coordinator


def test_switch_reports_firmware_charging_permission() -> None:
    enabled, _ = _switch(status_code=1)
    prohibited, _ = _switch(status_code=4)

    assert enabled.available
    assert enabled.is_on
    assert prohibited.available
    assert not prohibited.is_on


def test_switch_is_unavailable_without_supported_current() -> None:
    entity, _ = _switch(configured_current=None)

    assert not entity.available


@pytest.mark.asyncio
async def test_switch_sends_enable_and_disable_commands() -> None:
    entity, coordinator = _switch()

    await entity.async_turn_on()
    await entity.async_turn_off()

    assert [
        call.args[0] for call in coordinator.async_set_charging_enabled.await_args_list
    ] == [True, False]
