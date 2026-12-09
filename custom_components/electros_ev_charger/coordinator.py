"""WebSocket connection lifecycle and push updates."""

from __future__ import annotations

import asyncio
import calendar
import ipaddress
import logging
import re
import time
from dataclasses import replace
from datetime import datetime

from aiohttp import ClientError, ClientSession, ClientWebSocketResponse, WSMsgType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    ACK,
    CHARGING_CURRENTS,
    COMMAND_START,
    COMMAND_STOP,
    DOMAIN,
    RECONNECT_DELAY,
    WEBSOCKET_PATH,
)
from .protocol import ChargerData, parse_frame

_LOGGER = logging.getLogger(__name__)
_HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$", re.IGNORECASE)
_ENERGY_DELTA_TOLERANCE_KWH = 0.05
_ENERGY_MIN_INTERVAL_SECONDS = 5
_CONSERVATIVE_MAX_VOLTAGE = 260
_PHASES_UPPER_BOUND = 3
_MONTH_BOUNDARY_TIMEZONE_TOLERANCE_HOURS = 14


def _split_host(host: str) -> tuple[str, int | None]:
    """Validate a hostname/IP and return its normalized host and port."""
    value = host.strip()
    if not value or any(char in value for char in "/\\?#@"):
        raise ValueError("Invalid host")

    port: int | None = None
    ipv6 = False
    if value.startswith("["):
        closing = value.find("]")
        if closing < 0:
            raise ValueError("Invalid IPv6 address")
        host_part = value[1:closing]
        suffix = value[closing + 1 :]
        if suffix:
            if not suffix.startswith(":") or not suffix[1:].isdigit():
                raise ValueError("Invalid port")
            port = int(suffix[1:])
        ipv6 = True
    elif value.count(":") > 1:
        host_part = value
        ipv6 = True
    elif ":" in value:
        host_part, port_text = value.rsplit(":", 1)
        if not port_text.isdigit():
            raise ValueError("Invalid port")
        port = int(port_text)
    else:
        host_part = value

    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Invalid port")

    if ipv6:
        try:
            normalized = str(ipaddress.IPv6Address(host_part))
        except ipaddress.AddressValueError as err:
            raise ValueError("Invalid IPv6 address") from err
        normalized = f"[{normalized}]"
    else:
        try:
            normalized = str(ipaddress.IPv4Address(host_part))
        except ipaddress.AddressValueError:
            normalized = host_part.rstrip(".").encode("idna").decode("ascii").lower()
            labels = normalized.split(".")
            if not normalized or any(
                not _HOST_LABEL.fullmatch(label) for label in labels
            ):
                raise ValueError("Invalid hostname")

    return normalized, port


def canonical_host(host: str) -> str:
    """Return a safe, normalized host value suitable for config storage."""
    normalized, port = _split_host(host)
    return f"{normalized}:{port}" if port is not None else normalized


def host_unique_id(host: str) -> str:
    """Return a canonical key; implicit and explicit port 80 are equivalent."""
    normalized, port = _split_host(host)
    return f"{normalized}:{port or 80}".casefold()


def websocket_url(host: str) -> str:
    """Build the charger's local WebSocket URL from a host/IP input."""
    normalized, port = _split_host(host)
    authority = f"{normalized}:{port}" if port is not None else normalized
    return f"ws://{authority}{WEBSOCKET_PATH}"


class ElectroSCoordinator(DataUpdateCoordinator[ChargerData]):
    """Maintain one charger WebSocket and publish parsed messages."""

    def __init__(
        self, hass: HomeAssistant, config_entry: ConfigEntry, host: str
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=None,
        )
        self.host = canonical_host(host)
        self.session: ClientSession = async_get_clientsession(hass)
        self._task: asyncio.Task[None] | None = None
        self._ws: ClientWebSocketResponse | None = None
        self._send_lock = asyncio.Lock()
        self._stopping = False
        self._energy_month_start: datetime | None = None
        self._energy_last_reset: datetime | None = None
        self._last_month_energy_kwh: float | None = None
        self._last_energy_received_at: float | None = None

    @property
    def energy_last_reset(self) -> datetime | None:
        """Return the deterministic start of the current device meter month."""
        return self._energy_last_reset

    async def async_start(self) -> None:
        """Start the reconnecting background task."""
        self._stopping = False
        self._task = self.config_entry.async_create_background_task(
            self.hass, self._run(), f"{DOMAIN} websocket", eager_start=True
        )

    async def async_stop(self) -> None:
        """Cancel the receive loop; the WebSocket context closes its socket."""
        self._stopping = True
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        """Reconnect until unload, never logging transport payloads/errors."""
        while not self._stopping:
            try:
                async with self.session.ws_connect(
                    websocket_url(self.host), heartbeat=30
                ) as ws:
                    self._ws = ws
                    _LOGGER.debug("Connected to ElectroS charger")
                    try:
                        async for message in ws:
                            if message.type in (WSMsgType.TEXT, WSMsgType.BINARY):
                                await self._handle_message(ws, message.data)
                            elif message.type in (WSMsgType.CLOSED, WSMsgType.ERROR):
                                break
                    finally:
                        if self._ws is ws:
                            self._ws = None
            except asyncio.CancelledError:
                raise
            except (ClientError, OSError, TimeoutError, ValueError):
                # Exception strings and frames are deliberately excluded.
                _LOGGER.debug("ElectroS charger connection failed; retrying")
            if not self._stopping:
                self.async_set_updated_data(None)
                await asyncio.sleep(RECONNECT_DELAY)

    async def _handle_message(self, ws, payload: str | bytes) -> None:
        """Publish allow-listed values and acknowledge every received frame."""
        data = parse_frame(payload)
        if data is not None:
            self.async_set_updated_data(self._validate_monthly_energy(data))
        await ws.send_str(ACK)

    async def async_set_charging_enabled(self, enabled: bool) -> None:
        """Send the firmware's native start or stop command."""
        ws = self._ws
        if ws is None or ws.closed:
            raise HomeAssistantError("ElectroS charger is not connected")

        if enabled:
            configured_current = (
                self.data.configured_current if self.data is not None else None
            )
            try:
                current_index = CHARGING_CURRENTS.index(configured_current)
            except ValueError as err:
                raise HomeAssistantError(
                    "ElectroS charger did not report a supported charging current"
                ) from err
            command = f"{COMMAND_START}\n{current_index}\n0\n"
        else:
            command = COMMAND_STOP

        async with self._send_lock:
            if ws is not self._ws or ws.closed:
                raise HomeAssistantError("ElectroS charger disconnected")
            await ws.send_str(command)

    def _validate_monthly_energy(self, data: ChargerData) -> ChargerData:
        """Reject missing, decreasing, or implausibly fast monthly meter data.

        The device's month index identifies a known meter reset. Energy values
        are not accumulated locally; Home Assistant statistics receive the
        native month counter with a stable monthly ``last_reset`` timestamp.
        """
        month_index = data.current_month_index
        energy = data.energy_this_month_kwh
        if month_index is None or energy is None:
            return replace(data, monthly_energy_kwh=None)

        now = dt_util.now()
        month_start = _month_start_for_index(now, month_index)

        max_current = data.max_current
        if max_current is not None and max_current > 0:
            max_voltage = max(
                _CONSERVATIVE_MAX_VOLTAGE,
                data.max_grid_voltage or 0,
                data.grid_voltage or 0,
            )
            max_power_kw = max_current * max_voltage * _PHASES_UPPER_BOUND / 1000
            month_hours = (
                calendar.monthrange(month_start.year, month_start.month)[1] * 24
            )
            elapsed_hours = max((now - month_start).total_seconds() / 3600, 0)
            plausible_month_energy = (
                max_power_kw
                * min(
                    elapsed_hours + _MONTH_BOUNDARY_TIMEZONE_TOLERANCE_HOURS,
                    month_hours,
                )
                + _ENERGY_DELTA_TOLERANCE_KWH
            )
            if energy > plausible_month_energy:
                return replace(data, monthly_energy_kwh=None)

        if month_start != self._energy_month_start:
            self._energy_month_start = month_start
            self._energy_last_reset = month_start
            self._last_month_energy_kwh = energy
            self._last_energy_received_at = time.monotonic()
            return data

        if self._last_month_energy_kwh is not None:
            if energy < self._last_month_energy_kwh:
                return replace(data, monthly_energy_kwh=None)

            delta = energy - self._last_month_energy_kwh
            if delta > 0 and max_current is not None and max_current > 0:
                elapsed_seconds = max(
                    time.monotonic() - (self._last_energy_received_at or 0),
                    _ENERGY_MIN_INTERVAL_SECONDS,
                )
                plausible_delta = (
                    max_power_kw * elapsed_seconds / 3600 + _ENERGY_DELTA_TOLERANCE_KWH
                )
                if delta > plausible_delta:
                    return replace(data, monthly_energy_kwh=None)

        self._last_month_energy_kwh = energy
        self._last_energy_received_at = time.monotonic()
        return data


def _month_start_for_index(now: datetime, month_index: int) -> datetime:
    """Return a stable local month start closest to now for a device month."""
    candidates = (
        now.replace(
            year=year,
            month=month_index,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )
        for year in (now.year - 1, now.year, now.year + 1)
    )
    return min(candidates, key=lambda candidate: abs((candidate - now).total_seconds()))
