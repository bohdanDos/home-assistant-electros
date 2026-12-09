"""Coordinator behavior tests with a mocked WebSocket."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.exceptions import HomeAssistantError

import custom_components.electros_ev_charger.coordinator as coordinator_module
from custom_components.electros_ev_charger.coordinator import ElectroSCoordinator
from custom_components.electros_ev_charger.protocol import parse_frame

FIXTURE = Path(__file__).parent / "fixtures" / "sample_frame.txt"


def _energy_coordinator() -> ElectroSCoordinator:
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator._energy_month_start = None
    coordinator._energy_last_reset = None
    coordinator._last_month_energy_kwh = None
    coordinator._last_energy_received_at = None
    return coordinator


def _frame_for_month(month: int, energy_kwh: float):
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    counters = ["0"] * 12
    counters[month - 1] = str(round(energy_kwh * 1000))
    fields[31] = " ".join([str(month), *counters])
    data = parse_frame("\n".join(fields))
    assert data is not None
    return data


@pytest.mark.asyncio
async def test_handle_message_acknowledges_and_pushes_only_safe_data() -> None:
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator.hass = MagicMock()
    coordinator.async_set_updated_data = MagicMock()
    ws = MagicMock()
    ws.send_str = AsyncMock()

    await coordinator._handle_message(
        ws, "\n".join(["x"] * 6 + ["32", "16", "0", "0", "217"])
    )

    ws.send_str.assert_awaited_once_with("OK")
    pushed = coordinator.async_set_updated_data.call_args.args[0]
    assert pushed.grid_voltage == 217
    assert "sensitive" not in repr(pushed)


@pytest.mark.asyncio
async def test_charging_commands_match_firmware_protocol() -> None:
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator._send_lock = asyncio.Lock()
    coordinator.data = _frame_for_month(11, 27.343)
    ws = MagicMock()
    ws.closed = False
    ws.send_str = AsyncMock()
    coordinator._ws = ws

    await coordinator.async_set_charging_enabled(True)
    await coordinator.async_set_charging_enabled(False)

    assert [call.args[0] for call in ws.send_str.await_args_list] == [
        "start\n8\n0\n",
        "stop",
    ]


@pytest.mark.asyncio
async def test_charging_command_rejects_disconnected_socket() -> None:
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator._ws = None

    with pytest.raises(HomeAssistantError, match="not connected"):
        await coordinator.async_set_charging_enabled(False)


def test_monthly_energy_increases_and_idle_readings_are_preserved() -> None:
    coordinator = _energy_coordinator()

    first = coordinator._validate_monthly_energy(_frame_for_month(11, 27.343))
    second = coordinator._validate_monthly_energy(_frame_for_month(11, 27.350))
    idle = coordinator._validate_monthly_energy(_frame_for_month(11, 27.350))
    third = coordinator._validate_monthly_energy(_frame_for_month(11, 27.360))

    assert first.energy_this_month_kwh == 27.343
    assert second.energy_this_month_kwh == 27.350
    assert idle.energy_this_month_kwh == 27.350
    assert third.energy_this_month_kwh == 27.360
    assert first.current_month_index == second.current_month_index == 11
    assert first.energy_this_month_kwh != 1 + 27.343


def test_month_and_year_transitions_publish_new_counter_with_new_last_reset(
    monkeypatch,
) -> None:
    coordinator = _energy_coordinator()
    times = iter(
        (
            coordinator_module.dt_util.parse_datetime("2026-11-29T12:00:00+02:00"),
            coordinator_module.dt_util.parse_datetime("2026-12-01T00:00:05+02:00"),
            coordinator_module.dt_util.parse_datetime("2027-01-01T00:00:05+02:00"),
        )
    )
    monkeypatch.setattr(coordinator_module.dt_util, "now", lambda: next(times))
    coordinator._validate_monthly_energy(_frame_for_month(11, 45.600))
    november_reset = coordinator.energy_last_reset
    december = coordinator._validate_monthly_energy(_frame_for_month(12, 0.000))
    december_reset = coordinator.energy_last_reset
    january = coordinator._validate_monthly_energy(_frame_for_month(1, 0.150))
    january_reset = coordinator.energy_last_reset

    assert december.energy_this_month_kwh == 0
    assert january.energy_this_month_kwh == 0.150
    assert november_reset is not None and november_reset.day == 1
    assert december_reset is not None and december_reset.month == 12
    assert january_reset is not None and january_reset.year == 2027
    assert december_reset != november_reset
    assert january_reset != december_reset


def test_last_reset_is_stable_across_home_assistant_restart() -> None:
    first_coordinator = _energy_coordinator()
    first = first_coordinator._validate_monthly_energy(_frame_for_month(11, 27.343))
    first_reset = first_coordinator.energy_last_reset

    restarted_coordinator = _energy_coordinator()
    after_restart = restarted_coordinator._validate_monthly_energy(
        _frame_for_month(11, 27.343)
    )

    assert first.energy_this_month_kwh == after_restart.energy_this_month_kwh
    assert restarted_coordinator.energy_last_reset == first_reset


def test_same_month_decrease_and_implausible_increase_are_unavailable() -> None:
    coordinator = _energy_coordinator()
    initial = coordinator._validate_monthly_energy(_frame_for_month(11, 27.343))

    decrease = coordinator._validate_monthly_energy(_frame_for_month(11, 0.001))
    spike = coordinator._validate_monthly_energy(_frame_for_month(11, 1000.0))
    recovered = coordinator._validate_monthly_energy(_frame_for_month(11, 27.350))

    assert initial.energy_this_month_kwh == 27.343
    assert decrease.energy_this_month_kwh is None
    assert spike.energy_this_month_kwh is None
    assert recovered.energy_this_month_kwh == 27.350

    impossible_month = coordinator._validate_monthly_energy(
        _frame_for_month(11, 100_000)
    )
    assert impossible_month.energy_this_month_kwh is None


def test_new_month_reset_is_explicit_even_if_the_counter_is_higher(monkeypatch) -> None:
    coordinator = _energy_coordinator()
    times = iter(
        (
            coordinator_module.dt_util.parse_datetime("2026-11-30T23:59:00+02:00"),
            coordinator_module.dt_util.parse_datetime("2026-12-01T00:01:00+02:00"),
        )
    )
    monkeypatch.setattr(coordinator_module.dt_util, "now", lambda: next(times))
    november = coordinator._validate_monthly_energy(_frame_for_month(11, 45.600))
    november_reset = coordinator.energy_last_reset
    december = coordinator._validate_monthly_energy(_frame_for_month(12, 46.000))

    assert november.energy_this_month_kwh == 45.600
    assert december.energy_this_month_kwh == 46.000
    assert coordinator.energy_last_reset is not None
    assert coordinator.energy_last_reset != november_reset


def test_energy_counter_resumes_after_disconnect_without_integrating_twice() -> None:
    coordinator = _energy_coordinator()
    first = coordinator._validate_monthly_energy(_frame_for_month(11, 27.343))
    reset_time = coordinator.energy_last_reset

    after_disconnect = coordinator._validate_monthly_energy(
        _frame_for_month(11, 27.360)
    )

    assert first.energy_this_month_kwh == 27.343
    assert after_disconnect.energy_this_month_kwh == 27.360
    assert coordinator.energy_last_reset == reset_time


def test_missing_month_counter_does_not_become_zero() -> None:
    coordinator = _energy_coordinator()
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    fields[31] = "11 1000 2000"
    parsed = parse_frame("\n".join(fields))
    assert parsed is not None

    sanitized = coordinator._validate_monthly_energy(parsed)

    assert sanitized.energy_this_month_kwh is None


def test_websocket_url_supports_host_port_and_ipv6() -> None:
    from custom_components.electros_ev_charger.coordinator import websocket_url

    assert websocket_url("charger.local") == "ws://charger.local/ws"
    assert websocket_url("192.0.2.10:8080") == "ws://192.0.2.10:8080/ws"
    assert websocket_url("[2001:db8::1]") == "ws://[2001:db8::1]/ws"


def test_websocket_url_rejects_credentials_and_invalid_ports() -> None:
    from custom_components.electros_ev_charger.coordinator import websocket_url

    with pytest.raises(ValueError):
        websocket_url("charger.local:secret")
    with pytest.raises(ValueError):
        websocket_url("user:password@charger.local")


@pytest.mark.asyncio
async def test_run_reconnects_after_unexpected_disconnect(monkeypatch, caplog) -> None:
    caplog.set_level("DEBUG", logger=coordinator_module._LOGGER.name)
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator.host = "charger.local"
    coordinator._stopping = False
    coordinator.async_set_updated_data = MagicMock()

    class EmptySocket:
        def __init__(self, should_drop: bool) -> None:
            self.should_drop = should_drop

        def __aiter__(self):
            return self

        async def __anext__(self):
            if self.should_drop:
                self.should_drop = False
                from aiohttp import ClientConnectionError

                raise ClientConnectionError("sensitive-service-token")
            raise StopAsyncIteration

    connections = 0

    @asynccontextmanager
    async def socket_context(*_args, **_kwargs):
        nonlocal connections
        connections += 1
        yield EmptySocket(should_drop=connections == 1)

    coordinator.session = MagicMock()
    coordinator.session.ws_connect = MagicMock(side_effect=socket_context)
    sleeps = 0

    async def stop_after_retry(_delay):
        nonlocal sleeps
        sleeps += 1
        if sleeps == 2:
            coordinator._stopping = True

    monkeypatch.setattr(coordinator_module.asyncio, "sleep", stop_after_retry)

    await coordinator._run()

    assert coordinator.session.ws_connect.call_count == 2
    assert coordinator.async_set_updated_data.call_count == 2
    assert "sensitive-service-token" not in caplog.text


@pytest.mark.asyncio
async def test_async_stop_cancels_receive_task() -> None:
    coordinator = object.__new__(ElectroSCoordinator)
    coordinator._stopping = False
    coordinator.host = "charger.local"
    coordinator.async_set_updated_data = MagicMock()
    socket_entered = asyncio.Event()
    socket_closed = asyncio.Event()

    class WaitingSocket:
        def __aiter__(self):
            return self

        async def __anext__(self):
            await asyncio.Event().wait()

    @asynccontextmanager
    async def socket_context(*_args, **_kwargs):
        socket_entered.set()
        try:
            yield WaitingSocket()
        finally:
            socket_closed.set()

    coordinator.session = MagicMock()
    coordinator.session.ws_connect = MagicMock(side_effect=socket_context)
    coordinator._task = asyncio.create_task(coordinator._run())
    await socket_entered.wait()

    await coordinator.async_stop()

    assert coordinator._stopping
    assert coordinator._task is None
    assert socket_closed.is_set()
