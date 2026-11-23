"""Protocol parser tests using a sanitized realistic frame layout."""

from pathlib import Path

from custom_components.electros_ev_charger.protocol import parse_frame

FIXTURE = Path(__file__).parent / "fixtures" / "sample_frame.txt"


def test_sample_frame_parses_known_values() -> None:
    data = parse_frame(FIXTURE.read_text(encoding="utf-8"))

    assert data is not None
    assert data.grid_voltage == 217
    assert data.configured_current == 16
    assert data.max_current == 32
    assert data.actual_current == 0
    assert data.energy_kwh == 1.234567
    assert data.power_kw == 1.2345
    assert data.neutral_voltage == 216
    assert data.max_grid_voltage == 242
    assert data.min_grid_voltage == 188
    assert data.max_neutral_voltage == 241
    assert data.min_neutral_voltage == 187
    assert data.average_grid_voltage == 218
    assert data.average_neutral_voltage == 217
    assert data.status == "Waiting for vehicle"
    assert data.current_month_index == 11
    assert data.monthly_energy_kwh is not None
    assert data.monthly_energy_kwh[0] == 1
    assert data.monthly_energy_kwh[10] == 27.343
    assert data.monthly_energy_kwh[11] == 12
    assert data.energy_this_month_kwh == 27.343
    assert data.status_key == "waiting_for_vehicle"


def test_current_month_counter_uses_the_device_month_index() -> None:
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    counters = [f"{month * 1000}" for month in range(1, 13)]

    for month in range(1, 13):
        fields[31] = " ".join([str(month), *counters])
        data = parse_frame("\n".join(fields))
        assert data is not None
        assert data.energy_this_month_kwh == float(month)


def test_month_and_year_transition_does_not_accumulate_counter() -> None:
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    fields[31] = "12 " + " ".join(["1000"] * 11 + ["12000"])
    december = parse_frame("\n".join(fields))
    fields[31] = "1 " + " ".join(["2500"] + ["0"] * 11)
    january = parse_frame("\n".join(fields))

    assert december is not None and december.energy_this_month_kwh == 12
    assert january is not None and january.energy_this_month_kwh == 2.5


def test_malformed_monthly_counters_are_not_guessed() -> None:
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()

    fields[31] = "13 " + " ".join(["1000"] * 12)
    invalid_month = parse_frame("\n".join(fields))
    assert invalid_month is not None
    assert invalid_month.energy_this_month_kwh is None

    fields[31] = "11 " + " ".join(["bad"] * 11)
    missing_counter = parse_frame("\n".join(fields))
    assert missing_counter is not None
    assert missing_counter.energy_this_month_kwh is None

    fields[31] = "11 1000 2000"
    partial_payload = parse_frame("\n".join(fields))
    assert partial_payload is not None
    assert partial_payload.monthly_energy_kwh is None


def test_session_energy_values_are_not_accumulated() -> None:
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    fields[11] = "5000000"
    first = parse_frame("\n".join(fields))
    fields[11] = "2000000"
    after_reset = parse_frame("\n".join(fields))

    assert first is not None and first.energy_kwh == 5
    assert after_reset is not None and after_reset.energy_kwh == 2


def test_malformed_and_partial_frames_are_safe() -> None:
    assert parse_frame("") is None
    assert parse_frame("one field") is None

    data = parse_frame("\n".join(["x"] * 9))
    assert data is not None
    assert data.status_code is None
    assert data.grid_voltage is None
    assert data.energy_kwh is None


def test_sensitive_fields_are_not_part_of_parsed_data() -> None:
    fields = FIXTURE.read_text(encoding="utf-8").splitlines()
    fields[28] = "sensitive-service-token"
    fields[29] = "sensitive-device-password"
    raw = "\n".join(fields)
    data = parse_frame(raw)

    assert data is not None
    assert "sensitive-" not in repr(data)
    assert not hasattr(data, "wifi_password")


def test_bad_encoding_is_ignored() -> None:
    assert parse_frame(b"\xff\xfe") is None
