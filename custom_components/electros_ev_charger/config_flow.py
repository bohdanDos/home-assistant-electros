"""Config flow for ElectroS chargers."""

from __future__ import annotations

import asyncio

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONNECT_TIMEOUT, DOMAIN
from .coordinator import canonical_host, host_unique_id, websocket_url


async def validate_connection(hass: HomeAssistant, host: str) -> None:
    """Validate address and complete a bounded WebSocket handshake."""
    url = websocket_url(host)
    session = async_get_clientsession(hass)
    async with asyncio.timeout(CONNECT_TIMEOUT):
        async with session.ws_connect(
            url, timeout=ClientTimeout(total=CONNECT_TIMEOUT)
        ) as ws:
            # Some chargers send immediately. ACK any frame received during
            # validation, while never retaining or logging its contents.
            try:
                message = await ws.receive(timeout=0.25)
                if message.type.name in ("TEXT", "BINARY"):
                    await ws.send_str("OK")
            except TimeoutError:
                pass


class ElectroSConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a charger connection through the Home Assistant UI."""

    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                safe_host = canonical_host(host)
                await self.async_set_unique_id(host_unique_id(safe_host))
                self._abort_if_unique_id_configured()
                await validate_connection(self.hass, host)
            except TimeoutError:
                errors["base"] = "cannot_connect"
            except (ClientError, OSError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=safe_host, data={CONF_HOST: safe_host}
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(_config_entry: ConfigEntry) -> OptionsFlow:
        """Return a flow that can change the configured charger host."""
        return ElectroSOptionsFlow()


class ElectroSOptionsFlow(OptionsFlow):
    """Allow users to reconfigure the charger's local address."""

    async def async_step_init(self, user_input: dict | None = None):
        """Validate and save the updated host as an option."""
        errors: dict[str, str] = {}
        current_host = self.config_entry.options.get(
            CONF_HOST, self.config_entry.data[CONF_HOST]
        )

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                safe_host = canonical_host(host)
                unique_id = host_unique_id(safe_host)
                for entry in self.hass.config_entries.async_entries(DOMAIN):
                    if entry.entry_id == self.config_entry.entry_id:
                        continue
                    other_host = entry.options.get(CONF_HOST, entry.data[CONF_HOST])
                    if host_unique_id(other_host) == unique_id:
                        errors["base"] = "already_configured"
                        break
                if not errors:
                    await validate_connection(self.hass, safe_host)
            except TimeoutError:
                errors["base"] = "cannot_connect"
            except (ClientError, OSError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                if not errors:
                    self.hass.config_entries.async_update_entry(
                        self.config_entry, unique_id=unique_id
                    )
                    return self.async_create_entry(
                        title="", data={CONF_HOST: safe_host}
                    )

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str}),
                {CONF_HOST: current_host},
            ),
            errors=errors,
        )
