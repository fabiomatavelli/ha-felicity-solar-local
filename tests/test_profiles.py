"""Tests for battery profile matching and field parsing/scaling."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import homeassistant.util.dt as dt_util
import pytest

from custom_components.felicity_solar_local.profiles import (
    DEFAULT_PROFILE,
    FLA24100_PROFILE,
    FLA24460_EU_PROFILE,
    FLA48171_EU_PROFILE,
    FLA48300_PROFILE,
    FLA48460TG2_PROFILE,
    FLB48314TG1H_PROFILE,
    FLH48100UG1_PROFILE,
    FLH48100UG2_PROFILE,
    LUX_E_48100LG03_PROFILE,
    LUX_E_48250LG03_PROFILE,
    LUX_X_96050HG01_PROFILE,
    LUX_Y_48100HG01_PROFILE,
    PROFILES,
    firmware_version,
    is_inverter_payload,
    parse_common,
    select_profile,
)


def test_select_profile_matches_flb48314tg1h(sample_response: dict[str, Any]) -> None:
    assert select_profile(sample_response) is FLB48314TG1H_PROFILE


def test_profiles_have_unique_type_subtype() -> None:
    # select_profile() returns the first match, so a duplicate pair would make PROFILES order matter.
    assert len({(p.type_code, p.subtype_code) for p in PROFILES}) == len(PROFILES)


def test_select_profile_falls_back_to_default_for_unknown_model(
    sample_response: dict[str, Any],
) -> None:
    unknown = {**sample_response, "Type": 999, "SubType": 1}
    assert select_profile(unknown) is DEFAULT_PROFILE


def test_parse_scales_verified_fields_correctly(sample_response: dict[str, Any]) -> None:
    data = FLB48314TG1H_PROFILE.parse(sample_response)

    assert data["voltage"] == 54.04
    assert data["current"] == 34.2
    assert data["power"] == round(54.04 * 34.2, 2)
    assert data["soc"] == 96.0
    assert data["soh"] == 100.0
    assert data["capacity"] == 350.0
    assert data["cycle_count"] is None
    assert data["max_cell_voltage"] == 3.38
    assert data["min_cell_voltage"] == 3.376
    assert data["max_cell_number"] == 9
    assert data["min_cell_number"] == 1
    for i in range(1, 5):
        assert data[f"temperature_{i}"] == 26.0
    assert data["temperature_max"] == 26.0
    assert data["temperature_min"] == 26.0
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 32.0
    assert data["discharge_current_limit"] == 160.0
    assert data["serial_number"] == "075704831426060274"
    assert data["fault"] == 0
    assert data["warning"] == 0


def test_parse_extracts_all_16_cell_voltages(sample_response: dict[str, Any]) -> None:
    data = FLB48314TG1H_PROFILE.parse(sample_response)

    for i in range(16):
        assert data[f"cell_{i + 1}_voltage"] is not None

    assert data["cell_1_voltage"] == 3.376
    assert data["cell_9_voltage"] == 3.38  # matches BMaxMin's reported max


def test_parse_is_null_safe(sample_response: dict[str, Any]) -> None:
    # Batt[2][0] is observed as a JSON null on real hardware; parsing must not crash
    # even though this profile doesn't currently read from the Batt aggregate field.
    assert sample_response["Batt"][2][0] is None
    data = FLB48314TG1H_PROFILE.parse(sample_response)
    assert data["voltage"] is not None


@pytest.mark.parametrize("sentinel", [None, 65535, 32767])
def test_parse_treats_sentinels_as_missing(sample_response: dict[str, Any], sentinel: Any) -> None:
    modified = {**sample_response, "BattList": [[54040, 65535], [sentinel, -1]]}
    data = FLB48314TG1H_PROFILE.parse(modified)
    assert data["current"] is None
    assert data["power"] is None


def test_parse_keeps_raw_minus_one_as_a_reading(sample_response: dict[str, Any]) -> None:
    # Issue #129: an idle pack hovering around 0 A reports -0.1 A as raw -1.
    modified = {
        **sample_response,
        "BattList": [[55130, 65535], [-1, -1]],
        "BtemList": [[-1, 0, 10, 10] + [32767] * 4],
    }
    data = FLB48314TG1H_PROFILE.parse(modified)
    assert data["current"] == -0.1
    assert data["power"] == -5.51
    assert data["temperature_1"] == -0.1
    assert data["temperature_min"] == -0.1


def test_parse_temperature_max_min_are_none_when_all_probes_sentinel(
    sample_response: dict[str, Any],
) -> None:
    modified = {**sample_response, "BtemList": [[32767, 32767, 65535, 32767] + [32767] * 4]}
    data = DEFAULT_PROFILE.parse(modified)
    assert data["temperature_max"] is None
    assert data["temperature_min"] is None


def test_parse_temperature_max_min_skip_missing_probes(sample_response: dict[str, Any]) -> None:
    modified = {**sample_response, "BtemList": [[260, 65535, 250, 32767] + [32767] * 4]}
    data = DEFAULT_PROFILE.parse(modified)
    assert data["temperature_2"] is None
    assert data["temperature_4"] is None
    assert data["temperature_max"] == 26.0
    assert data["temperature_min"] == 25.0


@pytest.mark.parametrize(
    "fixture",
    [
        "sample_response",
        "fla24100_response",
        "fla24460_eu_response",
        "fla48171_eu_response",
        "fla48300_response",
        "fla48460tg2_response",
        "lux_e_48100lg03_response",
        "lux_e_48250lg03_response",
    ],
)
def test_temperatures_ignore_btemp_bank_aggregate(
    fixture: str, request: pytest.FixtureRequest
) -> None:
    # BTemp is a bank-level aggregate (BTemp[1] isn't even a temperature), so changing it
    # must not move any temperature sensor, on any profile including the generic one.
    raw = request.getfixturevalue(fixture)
    expected = select_profile(raw).parse(raw)
    modified = {**raw, "BTemp": [[999, 999], [769, 512]]}
    for profile in (select_profile(raw), DEFAULT_PROFILE):
        data = profile.parse(modified)
        for i in range(1, 5):
            assert data[f"temperature_{i}"] == expected[f"temperature_{i}"]
        assert data["temperature_max"] == expected["temperature_max"]
        assert data["temperature_min"] == expected["temperature_min"]


@pytest.mark.parametrize(("btemlist_value", "expected"), [(230, 23.0), (240, 24.0)])
def test_flb48314tg1h_temperatures_come_from_btemlist_not_btemp(
    sample_response: dict[str, Any], btemlist_value: int, expected: float
) -> None:
    # Live readings from two packs on firmware M1 203: BTemp[1] would parse as a bogus
    # 51.2 °C max, and BTemp[0] was identical on both, while the vendor app showed 23 °C and
    # 24 °C, matching each pack's BtemList.
    modified = {
        **sample_response,
        "BTemp": [[240, 230], [512, 256]],
        "BtemList": [[btemlist_value] * 4 + [32767] * 4],
    }
    data = FLB48314TG1H_PROFILE.parse(modified)
    for i in range(1, 5):
        assert data[f"temperature_{i}"] == expected
    assert data["temperature_max"] == expected
    assert data["temperature_min"] == expected


def test_default_profile_uses_same_shape(sample_response: dict[str, Any]) -> None:
    data = DEFAULT_PROFILE.parse(sample_response)
    assert data["voltage"] == 54.04
    assert DEFAULT_PROFILE.confidence == "best_effort"
    assert FLB48314TG1H_PROFILE.confidence == "verified"


@pytest.mark.parametrize(
    ("bstate", "expected"),
    [
        (320, "standby"),  # bits 6,8 only - neither 12 nor 13 set
        (832, "standby"),  # bits 6,8,9 - neither 12 nor 13 set
        (4416, "discharging"),  # bit 12 set, bit 13 clear
        (4928, "discharging"),
        (5056, "discharging"),
        (9024, "charging"),  # bit 13 set
        (9152, "charging"),  # tests/fixtures/sample_response.json's actual value
        (0, "standby"),
    ],
)
def test_parse_decodes_charging_state_from_bstate_bitmask(
    sample_response: dict[str, Any], bstate: int, expected: str
) -> None:
    modified = {**sample_response, "Bstate": bstate}
    data = FLB48314TG1H_PROFILE.parse(modified)
    assert data["charging_state"] == expected


def test_parse_charging_state_is_none_when_bstate_is_sentinel(
    sample_response: dict[str, Any],
) -> None:
    modified = {**sample_response, "Bstate": 65535}
    data = FLB48314TG1H_PROFILE.parse(modified)
    assert data["state"] is None
    assert data["charging_state"] is None


def test_parse_decodes_device_timestamp(sample_response: dict[str, Any]) -> None:
    # sample_response.json's "date" is "20260712121556".
    data = FLB48314TG1H_PROFILE.parse(sample_response)
    assert data["device_timestamp"] == datetime(
        2026, 7, 12, 12, 15, 56, tzinfo=dt_util.DEFAULT_TIME_ZONE
    )


@pytest.mark.parametrize(
    "date_value",
    [None, "", "not-a-date", "2026071212155", 20260712121556],
)
def test_parse_device_timestamp_is_none_for_missing_or_malformed_date(
    sample_response: dict[str, Any], date_value: Any
) -> None:
    modified = {**sample_response, "date": date_value}
    data = FLB48314TG1H_PROFILE.parse(modified)
    assert data["device_timestamp"] is None


def test_select_profile_matches_fla24100(fla24100_response: dict[str, Any]) -> None:
    assert select_profile(fla24100_response) is FLA24100_PROFILE
    assert FLA24100_PROFILE.confidence == "verified"


def test_fla24100_temperatures_come_from_btemlist_not_btemp(
    fla24100_response: dict[str, Any],
) -> None:
    assert fla24100_response["BTemp"][1] == [256, 512]
    data = FLA24100_PROFILE.parse(fla24100_response)
    assert data["temperature_1"] == 25.0
    assert data["temperature_2"] == 25.0
    assert data["temperature_3"] == 25.0
    assert data["temperature_4"] == 25.0
    assert data["temperature_max"] == 25.0
    assert data["temperature_min"] == 25.0


def test_fla24100_temperature_sentinel_slots_are_missing(
    fla24100_response: dict[str, Any],
) -> None:
    modified = {
        **fla24100_response,
        "BtemList": [[250, 240, 32767, 65535, 32767, 32767, 32767, 32767]],
    }
    data = FLA24100_PROFILE.parse(modified)
    assert data["temperature_1"] == 25.0
    assert data["temperature_2"] == 24.0
    assert data["temperature_3"] is None
    assert data["temperature_4"] is None
    assert data["temperature_max"] == 25.0
    assert data["temperature_min"] == 24.0


def test_fla24100_temperature_max_min_are_none_when_all_probes_sentinel(
    fla24100_response: dict[str, Any],
) -> None:
    modified = {
        **fla24100_response,
        "BtemList": [[32767, 32767, 32767, 32767, 32767, 32767, 32767, 32767]],
    }
    data = FLA24100_PROFILE.parse(modified)
    assert data["temperature_max"] is None
    assert data["temperature_min"] is None


def test_fla24100_core_fields_scale_like_common_profile(
    fla24100_response: dict[str, Any],
) -> None:
    data = FLA24100_PROFILE.parse(fla24100_response)

    assert data["voltage"] == 27.41
    assert data["current"] == 0.0
    assert data["power"] == 0.0
    assert data["soc"] == 100.0
    assert data["soh"] == 100.0
    assert data["capacity"] == 100.0
    assert data["cycle_count"] is None
    assert data["max_cell_voltage"] == 3.429
    assert data["min_cell_voltage"] == 3.415
    assert data["cell_1_voltage"] == 3.428
    assert data["cell_8_voltage"] == 3.429
    assert data["charging_state"] == "standby"
    assert data["warning"] == 4
    assert data["serial_number"] == "074502400000000000"


def test_select_profile_matches_fla48300(fla48300_response: dict[str, Any]) -> None:
    assert select_profile(fla48300_response) is FLA48300_PROFILE
    assert FLA48300_PROFILE.confidence == "verified"


def test_fla48300_uses_common_parsing(fla48300_response: dict[str, Any]) -> None:
    # The raw data reported in issue #42 lines up with the common field shape/scaling as-is
    # (capacity matches the "300" in FLA48300, cell voltages/min/max/count all agree).
    data = FLA48300_PROFILE.parse(fla48300_response)

    assert data["voltage"] == 56.16
    assert data["current"] == -0.2
    assert data["power"] == -11.23
    assert data["soc"] == 100.0
    assert data["soh"] == 100.0
    assert data["capacity"] == 300.0
    # Confirmed against the vendor app in issue #42.
    assert data["cycle_count"] == 219
    assert data["max_cell_voltage"] == 3.587
    assert data["min_cell_voltage"] == 3.443
    assert data["max_cell_number"] == 16
    assert data["min_cell_number"] == 9
    assert data["cell_1_voltage"] == 3.569
    assert data["cell_16_voltage"] == 3.587
    assert data["charging_state"] == "standby"
    assert data["warning"] == 4
    assert data["serial_number"] == "072604830000000000"
    # From BtemList; the old BTemp mapping read BTemp[1] = [256, 257] as 25.6/25.7 °C.
    assert data["temperature_1"] == 31.0
    assert data["temperature_2"] == 30.0
    assert data["temperature_3"] == 30.0
    assert data["temperature_4"] == 31.0
    assert data["temperature_max"] == 31.0
    assert data["temperature_min"] == 30.0
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 0.0
    assert data["discharge_current_limit"] == 150.0


def test_select_profile_matches_fla48460tg2(fla48460tg2_response: dict[str, Any]) -> None:
    assert select_profile(fla48460tg2_response) is FLA48460TG2_PROFILE
    assert FLA48460TG2_PROFILE.confidence == "verified"
    # Felicity's name for it, as in its catalog and on felicitysolar.com.
    assert FLA48460TG2_PROFILE.name == "FLA48460TG2-EU (GT2)"


def test_fla48460tg2_temperatures_come_from_btemlist_not_btemp(
    fla48460tg2_response: dict[str, Any],
) -> None:
    assert fla48460tg2_response["BTemp"][1] == [256, 256]
    data = FLA48460TG2_PROFILE.parse(fla48460tg2_response)
    assert data["temperature_1"] == 24.0
    assert data["temperature_2"] == 24.0
    assert data["temperature_3"] == 24.0
    assert data["temperature_4"] == 24.0
    assert data["temperature_max"] == 24.0
    assert data["temperature_min"] == 24.0


def test_fla48460tg2_temperature_sentinel_slots_are_missing(
    fla48460tg2_response: dict[str, Any],
) -> None:
    modified = {
        **fla48460tg2_response,
        "BtemList": [[240, 230, 32767, 65535, 32767, 32767, 32767, 32767]],
    }
    data = FLA48460TG2_PROFILE.parse(modified)
    assert data["temperature_1"] == 24.0
    assert data["temperature_2"] == 23.0
    assert data["temperature_3"] is None
    assert data["temperature_4"] is None
    assert data["temperature_max"] == 24.0
    assert data["temperature_min"] == 23.0


def test_fla48460tg2_temperature_max_min_are_none_when_all_probes_sentinel(
    fla48460tg2_response: dict[str, Any],
) -> None:
    modified = {
        **fla48460tg2_response,
        "BtemList": [[32767, 32767, 32767, 32767, 32767, 32767, 32767, 32767]],
    }
    data = FLA48460TG2_PROFILE.parse(modified)
    assert data["temperature_max"] is None
    assert data["temperature_min"] is None


def test_fla48460tg2_core_fields_scale_like_common_profile(
    fla48460tg2_response: dict[str, Any],
) -> None:
    data = FLA48460TG2_PROFILE.parse(fla48460tg2_response)

    assert data["voltage"] == 53.41
    assert data["current"] == 4.0
    assert data["power"] == 213.64
    assert data["soc"] == 75.0
    assert data["soh"] == 100.0
    # Known caveat: doesn't match the 460 Ah nameplate rating - see the FLA48460TG2_PROFILE
    # comment and the docs/verified-profiles.md notes for this model. Left unmodified since the field's
    # actual meaning on this model hasn't been identified.
    assert data["capacity"] == 500.0
    assert data["max_cell_voltage"] == 3.343
    assert data["min_cell_voltage"] == 3.341
    assert data["max_cell_number"] == 5
    assert data["min_cell_number"] == 2
    assert data["cell_1_voltage"] == 3.342
    assert data["charging_state"] == "charging"
    assert data["warning"] == 0
    assert data["serial_number"] == "**REDACTED**"
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 250.0
    assert data["discharge_current_limit"] == 250.0


@pytest.mark.parametrize(
    "fixture",
    [
        "sample_response",
        "fla24100_response",
        "fla24460_eu_response",
        "fla48171_eu_response",
        "fla48300_response",
        "fla48460tg2_response",
        "lux_e_48100lg03_response",
        "lux_e_48250lg03_response",
    ],
)
def test_cell_numbers_point_at_matching_cell_sensor(
    fixture: str, request: pytest.FixtureRequest
) -> None:
    # BMaxMin[1] is a 0-based index into BatcelList; the reported number must name the
    # cell_N_voltage sensor that actually holds the max/min voltage.
    raw = request.getfixturevalue(fixture)
    data = select_profile(raw).parse(raw)
    assert data[f"cell_{data['max_cell_number']}_voltage"] == data["max_cell_voltage"]
    assert data[f"cell_{data['min_cell_number']}_voltage"] == data["min_cell_voltage"]


def test_select_profile_matches_lux_e_48100lg03(lux_e_48100lg03_response: dict[str, Any]) -> None:
    assert select_profile(lux_e_48100lg03_response) is LUX_E_48100LG03_PROFILE
    assert LUX_E_48100LG03_PROFILE.confidence == "verified"


def test_lux_e_48100lg03_temperatures_come_from_btemlist_not_btemp(
    lux_e_48100lg03_response: dict[str, Any],
) -> None:
    # BTemp[1] would parse as a bogus 76.9 °C; the vendor app showed 20-21 °C (issue #59).
    assert lux_e_48100lg03_response["BTemp"][1] == [769, 256]
    data = LUX_E_48100LG03_PROFILE.parse(lux_e_48100lg03_response)
    assert data["temperature_1"] == 20.0
    assert data["temperature_2"] == 21.0
    assert data["temperature_3"] == 21.0
    assert data["temperature_4"] == 21.0
    assert data["temperature_max"] == 21.0
    assert data["temperature_min"] == 20.0


def test_lux_e_48100lg03_core_fields_scale_like_common_profile(
    lux_e_48100lg03_response: dict[str, Any],
) -> None:
    data = LUX_E_48100LG03_PROFILE.parse(lux_e_48100lg03_response)

    assert data["voltage"] == 52.84
    assert data["current"] == -2.4
    assert data["power"] == -126.82
    assert data["soc"] == 70.0
    assert data["soh"] == 100.0
    assert data["capacity"] == 100.0
    assert data["cycle_count"] is None
    assert data["max_cell_voltage"] == 3.304
    assert data["min_cell_voltage"] == 3.298
    assert data["max_cell_number"] == 11
    assert data["min_cell_number"] == 9
    assert data["cell_11_voltage"] == 3.304
    assert data["cell_9_voltage"] == 3.298
    assert data["charging_state"] == "discharging"
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 100.0
    assert data["discharge_current_limit"] == 100.0


def test_select_profile_matches_lux_e_48250lg03(lux_e_48250lg03_response: dict[str, Any]) -> None:
    assert select_profile(lux_e_48250lg03_response) is LUX_E_48250LG03_PROFILE
    assert LUX_E_48250LG03_PROFILE.confidence == "verified"


def test_lux_e_48250lg03_temperatures_come_from_btemlist_not_btemp(
    lux_e_48250lg03_response: dict[str, Any],
) -> None:
    # BTemp[1] would parse as a bogus 25.6 °C max; the vendor app showed 20 °C (issue #73).
    assert lux_e_48250lg03_response["BTemp"][1] == [256, 256]
    data = LUX_E_48250LG03_PROFILE.parse(lux_e_48250lg03_response)
    for i in range(1, 5):
        assert data[f"temperature_{i}"] == 20.0
    assert data["temperature_max"] == 20.0
    assert data["temperature_min"] == 20.0


def test_lux_e_48250lg03_core_fields_scale_like_common_profile(
    lux_e_48250lg03_response: dict[str, Any],
) -> None:
    data = LUX_E_48250LG03_PROFILE.parse(lux_e_48250lg03_response)

    assert data["voltage"] == 51.04
    assert data["current"] == 0.0
    assert data["power"] == 0.0
    assert data["soc"] == 22.0
    assert data["soh"] == 100.0
    assert data["capacity"] == 250.0
    assert data["cycle_count"] is None
    assert data["max_cell_voltage"] == 3.195
    assert data["min_cell_voltage"] == 3.18
    assert data["max_cell_number"] == 7
    assert data["min_cell_number"] == 8
    assert data["charging_state"] == "standby"
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 150.0
    assert data["discharge_current_limit"] == 150.0


def test_select_profile_matches_fla48171_eu(fla48171_eu_response: dict[str, Any]) -> None:
    assert select_profile(fla48171_eu_response) is FLA48171_EU_PROFILE
    assert FLA48171_EU_PROFILE.confidence == "verified"


def test_fla48171_eu_temperatures_come_from_btemlist_not_btemp(
    fla48171_eu_response: dict[str, Any],
) -> None:
    # BTemp[1] would parse as a bogus 25.6 °C max; the vendor app showed 20 °C (issue #69).
    assert fla48171_eu_response["BTemp"][1] == [256, 256]
    data = FLA48171_EU_PROFILE.parse(fla48171_eu_response)
    for i in range(1, 5):
        assert data[f"temperature_{i}"] == 20.0
    assert data["temperature_max"] == 20.0
    assert data["temperature_min"] == 20.0


def test_fla48171_eu_core_fields_scale_like_common_profile(
    fla48171_eu_response: dict[str, Any],
) -> None:
    data = FLA48171_EU_PROFILE.parse(fla48171_eu_response)

    assert data["voltage"] == 53.84
    assert data["current"] == -0.6
    assert data["power"] == -32.3
    assert data["soc"] == 100.0
    assert data["soh"] == 100.0
    # Known caveat: the vendor app/nameplate say 171 Ah (see FLA48171_EU_PROFILE).
    assert data["capacity"] == 200.0
    assert data["cycle_count"] == 2
    assert data["max_cell_voltage"] == 3.371
    assert data["min_cell_voltage"] == 3.356
    assert data["max_cell_number"] == 1
    assert data["min_cell_number"] == 6
    assert data["charging_state"] == "discharging"
    assert data["charge_voltage_limit"] == 57.6
    assert data["discharge_voltage_limit"] == 48.0
    assert data["charge_current_limit"] == 0.0
    assert data["discharge_current_limit"] == 120.0


def test_firmware_version_skips_unpopulated_slots(basic_info_response: dict[str, Any]) -> None:
    # DSwVer is 65535 (unpopulated) on this battery.
    assert firmware_version(basic_info_response) == "M1 203, M2 8, WiFi 2.10"


def test_firmware_version_none_without_versions() -> None:
    assert firmware_version(None) is None
    assert firmware_version({}) is None
    assert firmware_version({"M1SwVer": 65535}) is None


def test_is_inverter_payload_detects_type81_inverter(
    inverter_type81_response: dict[str, Any],
) -> None:
    assert is_inverter_payload(inverter_type81_response)
    # Falls back to the generic profile, where every battery reading parses as None.
    assert select_profile(inverter_type81_response) is DEFAULT_PROFILE
    data = DEFAULT_PROFILE.parse(inverter_type81_response)
    assert data["soc"] is None
    assert data["voltage"] is None


@pytest.mark.parametrize(
    "fixture_name",
    [
        "sample_response",
        "fla24100_response",
        "fla24460_eu_response",
        "fla48171_eu_response",
        "fla48300_response",
        "fla48460tg2_response",
        "flh48100ug1_response",
        "flh48100ug2_response",
        "lux_e_48100lg03_response",
        "lux_e_48250lg03_response",
        "lux_x_96050hg01_response",
        "lux_y_48100hg01_response",
    ],
)
def test_is_inverter_payload_false_for_every_battery(
    fixture_name: str, request: pytest.FixtureRequest
) -> None:
    assert not is_inverter_payload(request.getfixturevalue(fixture_name))


def test_select_profile_matches_fla24460_eu(fla24460_eu_response: dict[str, Any]) -> None:
    assert select_profile(fla24460_eu_response) is FLA24460_EU_PROFILE
    assert FLA24460_EU_PROFILE.confidence == "verified"


def test_fla24460_eu_temperatures_come_from_btemlist_not_btemp(
    fla24460_eu_response: dict[str, Any],
) -> None:
    # BTemp[1] would parse as a bogus 25.8 °C max; the vendor app showed 33 °C (issue #103).
    assert fla24460_eu_response["BTemp"][1] == [256, 258]
    data = FLA24460_EU_PROFILE.parse(fla24460_eu_response)
    assert [data[f"temperature_{i}"] for i in range(1, 5)] == [33.0, 33.0, 32.0, 33.0]
    assert data["temperature_max"] == 33.0
    assert data["temperature_min"] == 32.0


def test_fla24460_eu_core_fields_scale_like_common_profile(
    fla24460_eu_response: dict[str, Any],
) -> None:
    data = FLA24460_EU_PROFILE.parse(fla24460_eu_response)

    assert data["voltage"] == 28.33
    assert data["current"] == 0.0
    assert data["power"] == 0.0
    assert data["soc"] == 100.0
    assert data["soh"] == 100.0
    # Known caveat: the vendor app/nameplate say 460 Ah (see FLA24460_EU_PROFILE).
    assert data["capacity"] == 500.0
    assert data["cycle_count"] is None
    assert data["max_cell_voltage"] == 3.571
    assert data["min_cell_voltage"] == 3.514
    assert data["max_cell_number"] == 6
    assert data["min_cell_number"] == 4
    assert data["cell_8_voltage"] == 3.547
    assert data["cell_9_voltage"] is None
    assert data["charging_state"] == "standby"
    assert data["charge_voltage_limit"] == 28.8
    assert data["discharge_voltage_limit"] == 24.0
    assert data["charge_current_limit"] == 0.0
    assert data["discharge_current_limit"] == 200.0


# --- Felicity LUX-X-96050HG01 high-voltage stack, Type 119 / SubType 101 (issue #122) ---


def test_select_profile_matches_lux_x_96050hg01(lux_x_96050hg01_response: dict[str, Any]) -> None:
    profile = select_profile(lux_x_96050hg01_response)
    assert profile is LUX_X_96050HG01_PROFILE
    assert profile.name == "LUX-X-96050HG01"
    assert profile.confidence == "verified"


def test_lux_x_96050hg01_matches_vendor_app(lux_x_96050hg01_response: dict[str, Any]) -> None:
    data = LUX_X_96050HG01_PROFILE.parse(lux_x_96050hg01_response)
    assert data["voltage"] == 633.4
    assert data["current"] == -0.4
    assert data["power"] == -253.36
    assert data["charging_state"] == "discharging"
    assert data["soc"] == 54.0
    assert data["capacity"] == 50.0
    # BtemList holds unrelated fields on this model; BTemp[0] is the bank max/min (app: 12/9 °C).
    assert data["temperature_1"] is None
    assert data["temperature_max"] == 12.0
    assert data["temperature_min"] == 9.0
    # BTemp[1] = [257, 513]: the app shows "2-1" and "3-1" (zero-based probe).
    assert (data["temperature_max_module"], data["temperature_max_probe"]) == (2, 2)
    assert (data["temperature_min_module"], data["temperature_min_probe"]) == (3, 2)
    # BMaxMin[1] = [12, 512]: the app shows "1-12" and "3-0" (zero-based cell).
    assert data["max_cell_voltage"] == 3.287
    assert data["min_cell_voltage"] == 3.282
    assert (data["max_cell_module"], data["max_cell_index"]) == (1, 13)
    assert (data["min_cell_module"], data["min_cell_index"]) == (3, 1)
    assert data["min_cell_number"] == 33
    # 12 modules (BMSpara[0][0]); the slots past them stay missing rather than 0 V.
    assert data["hv_module_1_voltage"] == 52.36
    assert data["hv_module_12_voltage"] == 52.37
    assert data["hv_module_13_voltage"] is None
    assert data["cell_1_voltage"] == 3.284
    assert data["charge_voltage_limit"] == 710.4
    assert data["discharge_voltage_limit"] == 518.4


# --- Felicity FLH48100UG2 high-voltage stack, Type 119 / SubType 202 (issue #168) ---


def test_select_profile_matches_flh48100ug2(flh48100ug2_response: dict[str, Any]) -> None:
    profile = select_profile(flh48100ug2_response)
    assert profile is FLH48100UG2_PROFILE
    assert profile.confidence == "verified"
    assert profile.sensors == FLH48100UG1_PROFILE.sensors


def test_flh48100ug2_matches_vendor_app(flh48100ug2_response: dict[str, Any]) -> None:
    data = FLH48100UG2_PROFILE.parse(flh48100ug2_response)
    assert data["voltage"] == 323.9
    assert data["current"] == 6.7
    assert data["power"] == 2170.13  # app: 2170.13 W
    assert data["charging_state"] == "charging"
    assert data["soc"] == 29.0  # app: 28 %, aggregated with a delay
    assert data["soh"] == 97.0
    assert data["capacity"] == 100.0
    # BtemList holds unrelated fields; BTemp[0] is the bank max/min, BTemp[1] = [257, 1281].
    assert data["temperature_1"] is None
    assert (data["temperature_max"], data["temperature_min"]) == (11.0, 9.0)
    # The app shows "2-2" and "6-2".
    assert (data["temperature_max_module"], data["temperature_max_probe"]) == (2, 2)
    assert (data["temperature_min_module"], data["temperature_min_probe"]) == (6, 2)
    # BMaxMin[1] = [1288, 258]: the app shows "2-3" for the min; its max ("6-13") lagged.
    assert (data["max_cell_voltage"], data["min_cell_voltage"]) == (3.379, 3.374)
    assert (data["max_cell_module"], data["max_cell_index"]) == (6, 9)
    assert (data["min_cell_module"], data["min_cell_index"]) == (2, 3)
    assert (data["max_cell_number"], data["min_cell_number"]) == (89, 19)
    # 6 modules (BMSpara[0][0], app: 6); the slots past them stay missing rather than 0 V.
    assert [data[f"hv_module_{i}_voltage"] for i in range(1, 7)] == [
        53.9,
        53.86,
        53.84,
        53.91,
        53.86,
        53.89,
    ]
    assert data["hv_module_7_voltage"] is None
    assert data["cell_6_voltage"] == 3.375
    assert data["charge_voltage_limit"] == 355.2
    assert data["discharge_voltage_limit"] == 259.2
    assert data["charge_current_limit"] is None
    # 1403048100 is the FLH48100UCG2 control module's code, not the stack's model.
    assert data["model"] is None


# --- Felicity LUX-Y-48100HG01 high-voltage stack, Type 119 / SubType 200 (issue #167) ---


def test_select_profile_matches_lux_y_48100hg01(lux_y_48100hg01_response: dict[str, Any]) -> None:
    profile = select_profile(lux_y_48100hg01_response)
    assert profile is LUX_Y_48100HG01_PROFILE
    assert profile.name == "LUX-Y-48100HG01"
    assert profile.confidence == "verified"
    assert profile.sensors == FLH48100UG1_PROFILE.sensors


def test_lux_y_48100hg01_matches_vendor_app(lux_y_48100hg01_response: dict[str, Any]) -> None:
    data = LUX_Y_48100HG01_PROFILE.parse(lux_y_48100hg01_response)
    assert data["voltage"] == 641.3  # app: 641 V
    assert data["current"] == 1.1  # app: 0.8 A a few seconds earlier, both charging
    assert data["charging_state"] == "charging"
    assert data["soc"] == 62.0
    assert data["capacity"] == 100.0
    # BTemp[1] = [3, 2561]: the app shows "1-4" and "11-2".
    assert data["temperature_1"] is None
    assert (data["temperature_max"], data["temperature_min"]) == (22.0, 19.0)
    assert (data["temperature_max_module"], data["temperature_max_probe"]) == (1, 4)
    assert (data["temperature_min_module"], data["temperature_min_probe"]) == (11, 2)
    # BMaxMin[1] = [2572, 1026]: the app shows "11-13" and "5-3".
    assert (data["max_cell_voltage"], data["min_cell_voltage"]) == (3.352, 3.32)
    assert (data["max_cell_module"], data["max_cell_index"]) == (11, 13)
    assert (data["min_cell_module"], data["min_cell_index"]) == (5, 3)
    # 12 modules (BMSpara[0][0], app: 12); module 5 is the lowest, as in the app (52.98 V).
    assert data["hv_module_1_voltage"] == 53.34
    assert data["hv_module_5_voltage"] == 53.0
    assert data["hv_module_12_voltage"] == 53.43
    assert data["hv_module_13_voltage"] is None
    assert data["charge_voltage_limit"] == 710.4
    assert data["discharge_voltage_limit"] == 518.4
    # 1000110034 is the LUX-Y-48100HCG01 control module's code, not the stack's model.
    assert data["model"] is None


# --- Felicity FLH48100UG1 high-voltage stack, Type 119 / SubType 201 (PR #108) ---


def test_hv_profile_selection_and_real_fixture(flh48100ug1_response: dict[str, Any]) -> None:
    raw = flh48100ug1_response
    assert (raw["Type"], raw["SubType"]) == (119, 201)
    assert select_profile(raw) is FLH48100UG1_PROFILE
    data = FLH48100UG1_PROFILE.parse(raw)
    assert [data[f"hv_module_{i}_voltage"] for i in range(1, 6)] == [
        52.2,
        52.05,
        52.08,
        52.05,
        52.2,
    ]
    assert data["cell_1_voltage"] == 3.271
    assert data["cell_13_voltage"] == 3.273
    assert data["max_cell_voltage"] == 3.273
    assert data["min_cell_voltage"] == 3.263
    assert data["max_cell_module"] == 1
    assert data["max_cell_index"] == 13
    assert data["min_cell_module"] == 2
    assert data["min_cell_index"] == 2
    assert data["max_cell_number"] == 13
    assert data["min_cell_number"] == 18
    # The source contains a non-zero, signed current; verify scaling and sign.
    assert raw["BattList"][1][0] == -19
    assert data["current"] == -1.9
    assert data["power"] == round(data["voltage"] * data["current"], 2)


def test_hv_cell_module_1_naming_and_sensor_keys() -> None:
    descriptions = {x.key: x for x in FLH48100UG1_PROFILE.sensors}
    assert descriptions["cell_1_voltage"].translation_key == "module_1_cell_voltage"
    assert descriptions["cell_16_voltage"].translation_key == "module_1_cell_voltage"
    assert descriptions["hv_module_5_voltage"].translation_key == "hv_module_voltage"
    assert all(
        key in descriptions
        for key in (
            "max_cell_module",
            "max_cell_index",
            "min_cell_module",
            "min_cell_index",
            "temperature_max_module",
            "temperature_max_probe",
            "temperature_min_module",
            "temperature_min_probe",
        )
    )
    assert all(
        key not in descriptions
        for key in (
            "max_cell_location",
            "min_cell_location",
            "temperature_max_location",
            "temperature_min_location",
            "temperature_1",
            "temperature_2",
            "temperature_3",
            "temperature_4",
            "charge_current_limit",
            "discharge_current_limit",
        )
    )


def test_hv_outliers_remain_visible(flh48100ug1_response: dict[str, Any]) -> None:
    raw = flh48100ug1_response
    raw["BTemp"] = [[650, -210], [1, 769]]
    raw["BMaxMin"] = [[3750, 2400], [12, 257]]
    raw["BatcelList"][0][0] = 6500
    raw["BatcelList"][1][0] = 3750
    data = FLH48100UG1_PROFILE.parse(raw)
    assert data["temperature_max"] == 65.0
    assert data["temperature_min"] == -21.0
    assert data["max_cell_voltage"] == 3.75
    assert data["min_cell_voltage"] == 2.4
    assert data["cell_1_voltage"] == 3.75
    assert data["hv_module_1_voltage"] == 65.0
    assert data["max_cell_module"] == 1
    assert data["min_cell_module"] == 2


def test_hv_sentinels_and_invalid_positions_are_ignored(
    flh48100ug1_response: dict[str, Any],
) -> None:
    raw = flh48100ug1_response
    raw["BTemp"] = [[65535, 110], [1, 1028]]
    raw["BatcelList"][0][0] = 65535
    raw["BatcelList"][1][0] = 65535
    raw["BMaxMin"] = [[65535, 3200], [12, 1280]]
    data = FLH48100UG1_PROFILE.parse(raw)
    assert data["temperature_max"] is None
    assert data["temperature_min"] == 11.0
    assert data["temperature_min_module"] is None
    assert data["temperature_min_probe"] is None
    assert data["hv_module_1_voltage"] is None
    assert data["cell_1_voltage"] is None
    assert data["max_cell_voltage"] is None
    assert data["min_cell_voltage"] == 3.2
    assert data["min_cell_module"] is None
    assert data["min_cell_index"] is None
    assert data["min_cell_number"] is None


def test_hv_rejects_other_model(flh48100ug1_response: dict[str, Any]) -> None:
    raw = {**flh48100ug1_response, "Type": 112}
    with pytest.raises(ValueError, match="119"):
        FLH48100UG1_PROFILE.parse(raw)
    raw = {**flh48100ug1_response, "SubType": 7353}
    with pytest.raises(ValueError, match="119"):
        FLH48100UG1_PROFILE.parse(raw)


def test_hv_temperature_position_codes_confirmed_in_shine(
    flh48100ug1_response: dict[str, Any],
) -> None:
    """Real-time BTemp=13/11 C and 1/769 confirmed in Shine on 2026-11-13."""
    raw = flh48100ug1_response
    raw["BTemp"] = [[130, 110], [1, 769]]
    data = FLH48100UG1_PROFILE.parse(raw)
    assert data["temperature_max"] == 13.0
    assert data["temperature_min"] == 11.0
    assert (data["temperature_max_module"], data["temperature_max_probe"]) == (1, 2)
    assert (data["temperature_min_module"], data["temperature_min_probe"]) == (4, 2)


def test_hv_module_count_follows_bmspara_on_larger_stack(
    flh48100ug1_response: dict[str, Any],
) -> None:
    """An 8-module stack: BMSpara[0][0]=8 unlocks modules 6-8 and positions past module 5."""
    raw = flh48100ug1_response
    raw["BMSpara"] = [[8, 255]]
    raw["BatcelList"][0][5:8] = [5210, 5215, 5225]
    raw["BMaxMin"] = [[3280, 3260], [7 * 256 + 3, 5 * 256]]
    raw["BTemp"] = [[140, 110], [6 * 256 + 1, 1]]
    data = FLH48100UG1_PROFILE.parse(raw)
    assert [data[f"hv_module_{i}_voltage"] for i in range(1, 9)] == [
        52.2,
        52.05,
        52.08,
        52.05,
        52.2,
        52.1,
        52.15,
        52.25,
    ]
    assert all(data[f"hv_module_{i}_voltage"] is None for i in range(9, 17))
    assert (data["max_cell_module"], data["max_cell_index"]) == (8, 4)
    assert data["max_cell_number"] == 7 * 16 + 4
    assert (data["min_cell_module"], data["min_cell_index"]) == (6, 1)
    assert (data["temperature_max_module"], data["temperature_max_probe"]) == (7, 2)


def test_hv_module_count_follows_bmspara_on_smaller_stack(
    flh48100ug1_response: dict[str, Any],
) -> None:
    """A 4-module stack: slot 5 reads 0 and is reported as missing, not 0 V."""
    raw = flh48100ug1_response
    raw["BMSpara"] = [[4, 15]]
    raw["BatcelList"][0][4] = 0
    raw["BMaxMin"] = [[3273, 3263], [4 * 256 + 2, 257]]
    data = FLH48100UG1_PROFILE.parse(raw)
    assert data["hv_module_4_voltage"] == 52.05
    assert data["hv_module_5_voltage"] is None
    assert data["max_cell_module"] is None
    assert data["max_cell_number"] is None
    assert (data["min_cell_module"], data["min_cell_index"]) == (2, 2)


@pytest.mark.parametrize("bmspara", [None, [[0, 0]], [[17, 0]], [[65535, 0]]])
def test_hv_module_count_falls_back_to_five(
    flh48100ug1_response: dict[str, Any], bmspara: Any
) -> None:
    raw = flh48100ug1_response
    if bmspara is None:
        del raw["BMSpara"]
    else:
        raw["BMSpara"] = bmspara
    raw["BatcelList"][0][5] = 5210
    raw["BMaxMin"] = [[3273, 3263], [5 * 256, 4 * 256]]
    data = FLH48100UG1_PROFILE.parse(raw)
    assert data["hv_module_5_voltage"] == 52.2
    assert data["hv_module_6_voltage"] is None
    assert data["max_cell_module"] is None
    assert data["min_cell_module"] == 5


def test_parse_common_adds_catalog_model_and_rating(sample_response: dict[str, Any]) -> None:
    data = select_profile(sample_response).parse(sample_response)

    assert data["model"] == "FLB48314TG1-H"
    assert data["rated_capacity"] == 314
    assert data["rated_energy"] == 16.0
    # The BMS keeps reporting its SubType's capacity class.
    assert data["capacity"] == 350.0


def test_parse_common_names_the_model_within_a_shared_subtype(
    fla48300_response: dict[str, Any],
) -> None:
    data = FLA48300_PROFILE.parse(fla48300_response)
    assert (data["model"], data["rated_capacity"]) == ("FLA48300", 300)

    fla48280_eu = {**fla48300_response, "DevSN": "074504828000000000"}
    data = FLA48300_PROFILE.parse(fla48280_eu)
    assert (data["model"], data["rated_capacity"], data["rated_energy"]) == (
        "FLA48280-EU",
        280,
        14.3,
    )
    assert data["capacity"] == 300.0


def test_hv_stack_skips_catalog_model(flh48100ug1_response: dict[str, Any]) -> None:
    # 1402048100 is the FLH48100UCG1 control module's code, not the stack's model.
    raw = {**flh48100ug1_response, "DevSN": "140204810000000000"}
    data = select_profile(raw).parse(raw)

    assert data["model"] is None
    assert data["rated_capacity"] is None


def test_heating_state_decodes_bstate_bit_14_on_self_heating_packs(
    sample_response: dict[str, Any],
) -> None:
    # FLB48314TG1-H (product code 0757...): Bstate 9152 has bit 14 clear.
    assert parse_common(sample_response)["heating_state"] == "not_heating"
    heating = {**sample_response, "Bstate": sample_response["Bstate"] | 1 << 14}
    assert parse_common(heating)["heating_state"] == "heating"
    assert parse_common({**sample_response, "Bstate": 65535})["heating_state"] is None


def test_heating_state_absent_on_packs_without_a_heater(
    fla24100_response: dict[str, Any],
) -> None:
    assert parse_common(fla24100_response)["heating_state"] is None


def test_parses_flb48314tg1_h_on_wifi_2_19(
    flb48314tg1_h_wifi_2_19_response: dict[str, Any],
) -> None:
    # Same battery as sample_response, after its WiFi module went 2.10 -> 2.19.
    raw = flb48314tg1_h_wifi_2_19_response
    data = select_profile(raw).parse(raw)

    assert data["cycle_count"] == 69
    assert data["voltage"] == 53.6
    assert data["current"] == 17.7
    assert data["soc"] == 78.0
    assert data["capacity"] == 350.0
    assert data["rated_capacity"] == 314
    assert data["temperature_max"] == 18.0
    assert data["model"] == "FLB48314TG1-H"


def test_bank_values_of_a_two_pack_bank(sample_response: dict[str, Any]) -> None:
    data = select_profile(sample_response).parse(sample_response)
    assert data["bank_pack_count"] == 2
    assert data["bank_soc"] == 96.0
    assert data["bank_voltage"] == 54.0
    assert data["bank_current"] == 56.6
    assert data["bank_power"] == 3056.4
    assert data["bank_temperature_max"] == 26.0
    assert data["bank_temperature_min"] == 26.0
    # Twice this pack's own 32 A and 160 A limits.
    assert data["bank_charge_current_limit"] == 64.0
    assert data["bank_discharge_current_limit"] == 320.0


# BattList[1][0], BatsocList[0][0], BLVolCu[1] and Batt[1][0] of four packs in one bank, read
# within a few seconds of each other. The first is an FLB48314TG1, the others FLB48314TG1-H.
FOUR_PACK_BANK = (
    (75, 7800, [1600, 1600], 309),
    (74, 7500, [1440, 1600], 308),
    (79, 7500, [1600, 1600], 306),
    (77, 7500, [1600, 1600], 301),
)


def test_bank_values_match_the_sum_of_four_live_packs(sample_response: dict[str, Any]) -> None:
    readings = [
        FLB48314TG1H_PROFILE.parse(
            {
                **sample_response,
                "BMSpara": [[4, 30]],
                "Batt": [[53600], [bank_current], [None]],
                "Batsoc": [[7500, 1000, 1400000]],
                "BattList": [[53570, 65535], [current, -1]],
                "BatsocList": [[soc, 1000, 350000]],
                "BTemp": [[110, 100], [256, 1024]],
                "LVolCur": [[576, 480], [6240, 6400]],
                "BLVolCu": [[576, 480], limits],
            }
        )
        for current, soc, limits, bank_current in FOUR_PACK_BANK
    ]
    total = sum(data["current"] for data in readings)
    for data in readings:
        assert data["bank_pack_count"] == 4
        assert data["bank_soc"] == 75.0
        assert data["bank_current"] == pytest.approx(total, abs=0.5)
        assert (data["bank_temperature_max"], data["bank_temperature_min"]) == (11.0, 10.0)
    for limit in ("charge_current_limit", "discharge_current_limit"):
        assert readings[0][f"bank_{limit}"] == pytest.approx(sum(data[limit] for data in readings))


@pytest.mark.parametrize("bmspara", [None, [], [[1, 2]], [[0, 0]], [[65535, 0]], [["2", 6]]])
def test_bank_values_are_none_without_a_second_pack(
    sample_response: dict[str, Any], bmspara: Any
) -> None:
    data = FLB48314TG1H_PROFILE.parse({**sample_response, "BMSpara": bmspara})
    assert all(value is None for key, value in data.items() if key.startswith("bank_"))
    assert data["voltage"] == 54.04


def test_bank_power_is_none_without_bank_current(sample_response: dict[str, Any]) -> None:
    data = FLB48314TG1H_PROFILE.parse({**sample_response, "Batt": [[54000], [65535], [None]]})
    assert data["bank_voltage"] == 54.0
    assert data["bank_current"] is None
    assert data["bank_power"] is None


def test_bank_values_match_two_live_fla48460tg2_packs(
    fla48460tg2_response: dict[str, Any],
) -> None:
    # Both packs of one bank while charging, read 7 s apart (issue #50).
    readings = [
        FLA48460TG2_PROFILE.parse(
            {
                **fla48460tg2_response,
                "Batt": [[bank_voltage], [bank_current], [None]],
                "Batsoc": [[1750, 1000, 1000000]],
                "BattList": [[voltage, 65535], [current, -1]],
                "BTemp": [[220, 210], [256, 512]],
                "BtemList": [[*probes, 32767, 32767, 32767, 32767]],
            }
        )
        for voltage, current, probes, bank_voltage, bank_current in (
            (52130, 56, [220, 220, 220, 220], 52100, 114),
            (52170, 66, [210, 220, 210, 210], 52200, 121),
        )
    ]
    for data in readings:
        assert data["bank_pack_count"] == 2
        assert data["bank_soc"] == 17.5
        assert data["bank_current"] == pytest.approx(sum(d["current"] for d in readings), abs=1)
        assert data["bank_temperature_max"] == max(d["temperature_max"] for d in readings)
        assert data["bank_temperature_min"] == min(d["temperature_min"] for d in readings)
        for limit in ("charge_current_limit", "discharge_current_limit"):
            assert data[f"bank_{limit}"] == sum(d[limit] for d in readings)


def test_bank_values_match_four_live_fla48280_eu_packs(fla48300_response: dict[str, Any]) -> None:
    # All four FLA48280-EU packs of one bank while discharging, read within 0.15 s (issue #132).
    readings = [
        FLA48300_PROFILE.parse(
            {
                **fla48300_response,
                "BMSpara": [[4, 30]],
                "Batt": [[51800], [bank_current], [None]],
                "Batsoc": [[bank_soc, 1000, 1200000]],
                "BattList": [[voltage, 65535], [current, -1]],
                "BatsocList": [[soc, 1000, 300000]],
                "BTemp": [[170, 160], [512, 256]],
                "BtemList": [[*probes, 32767, 32767, 32767, 32767]],
                "LVolCur": [[576, 480], [6000, 6000]],
                "BLVolCu": [[576, 480], [1500, 1500]],
            }
        )
        for voltage, current, soc, probes, bank_current, bank_soc in (
            (51810, -345, 3600, [160, 160, 160, 160], -1284, 4020),
            (51800, -312, 4200, [170, 160, 160, 170], -1286, 4020),
            (51870, -310, 4300, [170, 170, 170, 170], -1285, 4050),
            (51900, -319, 4100, [170, 170, 170, 170], -1288, 4020),
        )
    ]
    for data in readings:
        assert data["bank_pack_count"] == 4
        assert data["bank_voltage"] == 51.8
        assert data["bank_current"] == pytest.approx(sum(d["current"] for d in readings), abs=0.3)
        # Close to the 40.5 % average of the packs' own SOCs.
        assert data["bank_soc"] == pytest.approx(40.5, abs=0.5)
        assert data["bank_temperature_max"] == max(d["temperature_max"] for d in readings)
        assert data["bank_temperature_min"] == min(d["temperature_min"] for d in readings)
        for limit in ("charge_current_limit", "discharge_current_limit"):
            assert data[f"bank_{limit}"] == sum(d[limit] for d in readings)


def test_bank_values_only_on_the_checked_profiles() -> None:
    for profile in (*PROFILES, DEFAULT_PROFILE):
        has_bank = any(desc.key.startswith("bank_") for desc in profile.sensors)
        assert has_bank is (
            profile in (FLA48300_PROFILE, FLA48460TG2_PROFILE, FLB48314TG1H_PROFILE)
        )
