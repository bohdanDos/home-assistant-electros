"""Pure parsing helpers for ElectroS newline-delimited frames.

Only explicitly allow-listed numeric/status values and the bounded device
timestamp leave this module. Raw frames may contain credentials and are never
included in exceptions or logs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .const import STATUS_CODES, STATUS_KEYS


@dataclass(frozen=True, slots=True)
class ChargerData:
    """Safe, parsed values from one charger frame."""

    max_current: float | None = None
    configured_current: float | None = None
    status_code: int | None = None
    actual_current: float | None = None
    grid_voltage: float | None = None
    energy_kwh: float | None = None
    power_kw: float | None = None
    neutral_voltage: float | None = None
    timestamp: str | None = None
    max_grid_voltage: float | None = None
    min_grid_voltage: float | None = None
    max_neutral_voltage: float | None = None
    min_neutral_voltage: float | None = None
    average_grid_voltage: float | None = None
    average_neutral_voltage: float | None = None
    current_month_index: int | None = None
    monthly_energy_kwh: tuple[float | None, ...] | None = None

    @property
    def status(self) -> str | None:
        """Return a human-readable status without exposing unknown payloads."""
        if self.status_code is None:
            return None
        return STATUS_CODES.get(self.status_code, f"Unknown ({self.status_code})")

    @property
    def status_key(self) -> str | None:
        """Return the stable, translatable enum state for the status sensor."""
        if self.status_code is None:
            return None
        return STATUS_KEYS.get(self.status_code, "unknown")

    @property
    def energy_this_month_kwh(self) -> float | None:
        """Return the one-based current-month counter from field 31."""
        if (
            self.current_month_index is None
            or not 1 <= self.current_month_index <= 12
            or self.monthly_energy_kwh is None
        ):
            return None
        return self.monthly_energy_kwh[self.current_month_index - 1]


def _number(fields: list[str], index: int, divisor: float = 1) -> float | None:
    """Parse a finite number from a field, returning None for bad/missing data."""
    if index >= len(fields):
        return None
    try:
        value = float(fields[index].strip()) / divisor
    except (ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _integer(fields: list[str], index: int) -> int | None:
    value = _number(fields, index)
    return int(value) if value is not None and value.is_integer() else None


def parse_frame(frame: str | bytes) -> ChargerData | None:
    """Parse one complete newline-separated frame without retaining raw data."""
    if isinstance(frame, bytes):
        try:
            frame = frame.decode("utf-8")
        except UnicodeDecodeError:
            return None
    # One payload is a record whose positional fields are newline separated.
    # Keep empty fields because positions are significant.
    fields = frame.rstrip("\r\n").splitlines()
    if not fields or (len(fields) == 1 and not fields[0]):
        return None
    fields = [field.strip() for field in fields]

    # Accept one-line captures commonly copied from serial monitors as a
    # convenience; newline-separated fields remain the canonical protocol.
    if len(fields) == 1:
        fields = fields[0].split(";") if ";" in fields[0] else fields[0].split(",")
    if len(fields) < 9:
        return None

    month_values: tuple[float | None, ...] | None = None
    month_index: int | None = None
    if len(fields) > 31 and fields[31].strip():
        monthly = fields[31].split()
        if len(monthly) >= 13:
            try:
                parsed_month_index = int(monthly[0])
            except ValueError:
                parsed_month_index = None
            month_index = (
                parsed_month_index
                if parsed_month_index is not None and 1 <= parsed_month_index <= 12
                else None
            )
            month_values = tuple(_safe_float(value, 1000) for value in monthly[1:13])

    timestamp = fields[15].strip() if len(fields) > 15 and fields[15].strip() else None
    # Timestamp is documented as a safe device time value, but bound its size
    # and reject control characters before exposing it as an attribute.
    if timestamp and (len(timestamp) > 40 or any(ord(char) < 32 for char in timestamp)):
        timestamp = None

    return ChargerData(
        max_current=_number(fields, 6),
        configured_current=_number(fields, 7),
        status_code=_integer(fields, 8),
        actual_current=_number(fields, 9, 10),
        grid_voltage=_number(fields, 10),
        energy_kwh=_number(fields, 11, 1_000_000),
        power_kw=_number(fields, 12, 10_000),
        neutral_voltage=_number(fields, 13),
        timestamp=timestamp,
        max_grid_voltage=_number(fields, 16),
        min_grid_voltage=_number(fields, 17),
        max_neutral_voltage=_number(fields, 18),
        min_neutral_voltage=_number(fields, 19),
        average_grid_voltage=_number(fields, 20),
        average_neutral_voltage=_number(fields, 21),
        current_month_index=month_index,
        monthly_energy_kwh=month_values,
    )


def _safe_float(value: str, divisor: float) -> float | None:
    try:
        parsed = float(value) / divisor
    except (ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None
