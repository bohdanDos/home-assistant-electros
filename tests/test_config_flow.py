"""Config flow tests using mocked local WebSocket validation."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.const import CONF_HOST

import custom_components.electros_ev_charger.config_flow as config_flow_module
from custom_components.electros_ev_charger.config_flow import (
    ElectroSConfigFlow,
    ElectroSOptionsFlow,
)


@pytest.mark.asyncio
async def test_user_flow_validates_and_stores_normalized_host(monkeypatch) -> None:
    flow = ElectroSConfigFlow()
    flow.hass = MagicMock()
    set_unique_id = AsyncMock()
    monkeypatch.setattr(flow, "async_set_unique_id", set_unique_id)
    monkeypatch.setattr(flow, "_abort_if_unique_id_configured", MagicMock())
    create_entry = MagicMock(return_value={"type": "create_entry"})
    monkeypatch.setattr(flow, "async_create_entry", create_entry)
    validate = AsyncMock()
    monkeypatch.setattr(config_flow_module, "validate_connection", validate)

    result = await flow.async_step_user({CONF_HOST: "CHARGER.Local"})

    assert result == {"type": "create_entry"}
    set_unique_id.assert_awaited_once_with("charger.local:80")
    validate.assert_awaited_once_with(flow.hass, "CHARGER.Local")
    create_entry.assert_called_once_with(
        title="charger.local", data={CONF_HOST: "charger.local"}
    )


@pytest.mark.asyncio
async def test_options_flow_reconfigures_host(monkeypatch) -> None:
    entry = MagicMock()
    entry.entry_id = "entry-id"
    entry.data = {CONF_HOST: "old-charger.local"}
    entry.options = {}

    entries = MagicMock()
    entries.async_get_known_entry.return_value = entry
    entries.async_entries.return_value = [entry]
    hass = MagicMock()
    hass.config_entries = entries

    flow = ElectroSOptionsFlow()
    flow.hass = hass
    flow.handler = entry.entry_id
    create_entry = MagicMock(return_value={"type": "create_entry"})
    monkeypatch.setattr(flow, "async_create_entry", create_entry)
    validate = AsyncMock()
    monkeypatch.setattr(config_flow_module, "validate_connection", validate)

    result = await flow.async_step_init({CONF_HOST: "NEW-Charger.local"})

    assert result == {"type": "create_entry"}
    validate.assert_awaited_once_with(hass, "new-charger.local")
    entries.async_update_entry.assert_called_once_with(
        entry, unique_id="new-charger.local:80"
    )
    create_entry.assert_called_once_with(
        title="", data={CONF_HOST: "new-charger.local"}
    )
