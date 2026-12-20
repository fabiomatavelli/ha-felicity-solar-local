"""End-to-end test: config entry setup produces the expected sensor entities."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.felicity_solar_local.const import (
    CONF_ENABLE_RAW_DATA_SENSOR,
    CONF_HOST,
    CONF_PORT,
    DOMAIN,
)

pytestmark = pytest.mark.asyncio

API_PATH = "custom_components.felicity_solar_local.coordinator.FelicityLocalClient.async_get_data"
DATE_INFO_PATH = (
    "custom_components.felicity_solar_local.coordinator.FelicityLocalClient.async_get_date_info"
)


async def test_setup_entry_creates_sensors_with_correct_state(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=serial,
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)

    voltage_entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_voltage")
    assert voltage_entity_id is not None
    voltage_state = hass.states.get(voltage_entity_id)
    assert voltage_state is not None
    assert float(voltage_state.state) == 54.04

    # Per-cell voltage sensors are registered but disabled by default (16 of them would
    # otherwise clutter the entity list) - confirm registration without expecting a state.
    cell_entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_cell_1_voltage")
    assert cell_entity_id is not None
    assert registry.entities[cell_entity_id].disabled is True


async def test_raw_data_sensor_absent_by_default(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=serial,
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_raw_data") is None


async def test_raw_data_sensor_present_when_enabled(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=serial,
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
        options={CONF_ENABLE_RAW_DATA_SENSOR: True},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    raw_entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_raw_data")
    assert raw_entity_id is not None
    raw_state = hass.states.get(raw_entity_id)
    assert raw_state is not None
    assert raw_state.attributes["profile"] == "FLB48314TG1-H"
    assert raw_state.attributes["profile_confidence"] == "verified"
    assert raw_state.attributes["raw"]["DevSN"] == serial


async def test_setup_entry_creates_charging_state_sensor(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=serial,
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_charging_state")
    assert entity_id is not None
    assert registry.entities[entity_id].disabled is False

    state = hass.states.get(entity_id)
    assert state is not None
    # sample_response.json's Bstate (9152) has bit 13 set -> charging.
    assert state.state == "charging"
    assert state.attributes["options"] == ["charging", "discharging", "standby"]
    assert state.attributes["device_class"] == "enum"


async def test_unload_entry(hass: HomeAssistant, sample_response: dict[str, Any]) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state.value == "not_loaded"


async def _setup(hass: HomeAssistant, response: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def test_device_timestamp_sensor_disabled_by_default(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # It changes on every poll, so it's registered but left disabled to spare the recorder.
    serial = sample_response["DevSN"]
    await _setup(hass, sample_response)

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_device_timestamp")
    assert entity_id is not None
    assert registry.entities[entity_id].disabled is True
    assert hass.states.get(entity_id) is None


async def test_cycle_count_sensor_created_when_firmware_reports_it(
    hass: HomeAssistant, fla48300_response: dict[str, Any]
) -> None:
    serial = fla48300_response["DevSN"]
    await _setup(hass, fla48300_response)

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_cycle_count")
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "219"


async def test_cycle_count_sensor_skipped_when_firmware_omits_it(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # sample_response.json comes from firmware that doesn't send BmsCnt (issue #58).
    assert "BmsCnt" not in sample_response
    serial = sample_response["DevSN"]
    await _setup(hass, sample_response)

    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_cycle_count") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_voltage") is not None


async def test_stale_cycle_count_entity_removed_when_firmware_omits_it(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # Earlier versions always registered cycle_count, leaving it stuck at "unknown".
    serial = sample_response["DevSN"]
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", DOMAIN, f"{serial}_cycle_count")

    await _setup(hass, sample_response)

    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_cycle_count") is None


async def test_hv_module_sensors_match_stack_size(
    hass: HomeAssistant, lux_y_48100hg01_response: dict[str, Any]
) -> None:
    # A 4-module stack: module 5 is dropped (also an entity left over from the fixed
    # 5-module profile), and no entities are created for the unused slots 6-16.
    response = lux_y_48100hg01_response
    response["BMSpara"] = [[4, 15]]
    response["BatcelList"][0][4] = 0
    response["DevSN"] = serial = "1402048100000000001"  # the fixture's serial was stripped
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", DOMAIN, f"{serial}_hv_module_5_voltage")

    await _setup(hass, response)

    def module_entity(i: int) -> str | None:
        return registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_hv_module_{i}_voltage")

    assert all(module_entity(i) is not None for i in range(1, 5))
    assert all(module_entity(i) is None for i in range(5, 17))


def _battery_device(hass: HomeAssistant, serial: str) -> dr.DeviceEntry | None:
    # Looked up through an entity rather than by identifier: device_registry's
    # async_get_device() is deprecated in newer Home Assistant releases.
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{serial}_voltage")
    assert entity_id is not None
    device_id = er.async_get(hass).entities[entity_id].device_id
    assert device_id is not None
    return dr.async_get(hass).async_get(device_id)


async def test_device_reports_firmware_version(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    await _setup(hass, sample_response)

    device = _battery_device(hass, sample_response["DevSN"])
    assert device is not None
    assert device.sw_version == "M1 203, M2 8, WiFi 2.10"


@pytest.mark.parametrize(
    ("codes", "model_id"),
    [({}, "112 / 7353"), ({"SubType": None}, None)],
)
async def test_device_reports_type_codes_as_model_id(
    hass: HomeAssistant,
    sample_response: dict[str, Any],
    codes: dict[str, Any],
    model_id: str | None,
) -> None:
    await _setup(hass, {**sample_response, **codes})

    device = _battery_device(hass, sample_response["DevSN"])
    assert device is not None
    assert device.model_id == model_id


async def test_serial_number_is_on_the_device_not_a_sensor(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # Up to 1.15.0 it was a sensor, so one may be left in the registry.
    serial = sample_response["DevSN"]
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", DOMAIN, f"{serial}_serial_number")

    await _setup(hass, sample_response)

    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_serial_number") is None
    device = _battery_device(hass, serial)
    assert device is not None
    assert device.serial_number == serial


async def test_device_without_firmware_info(
    hass: HomeAssistant, sample_response: dict[str, Any], mock_basic_info: AsyncMock
) -> None:
    # Older WiFi modules may not answer the basic-info query at all.
    mock_basic_info.return_value = None
    await _setup(hass, sample_response)

    device = _battery_device(hass, sample_response["DevSN"])
    assert device is not None
    assert device.sw_version is None


async def test_device_model_and_rating_come_from_the_catalog(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # The FLB48314TG1-H's serial starts with its product code, 0757048314.
    await _setup(hass, sample_response)
    serial = sample_response["DevSN"]
    registry = er.async_get(hass)

    device = _battery_device(hass, serial)
    assert device is not None
    assert device.model == "FLB48314TG1-H"
    rated_capacity = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_rated_capacity")
    rated_energy = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_rated_energy")
    assert rated_capacity is not None
    assert rated_energy is not None
    assert hass.states.get(rated_capacity).state == "314"
    assert hass.states.get(rated_energy).state == "16.0"


async def test_device_model_names_the_exact_model_within_a_subtype(
    hass: HomeAssistant, lux_e_48250lg03_response: dict[str, Any]
) -> None:
    # SubType 7250 covers the LUX-E-48250LG03 and the FLA48200-P (#129), among others.
    response = {**lux_e_48250lg03_response, "DevSN": "073904820000000000"}
    await _setup(hass, response)

    device = _battery_device(hass, response["DevSN"])
    assert device is not None
    assert device.model == "FLA48200-P"


async def test_device_model_falls_back_to_profile_without_catalog_match(
    hass: HomeAssistant, lux_e_48250lg03_response: dict[str, Any]
) -> None:
    response = {**lux_e_48250lg03_response, "DevSN": "999999999900000000"}
    await _setup(hass, response)
    serial = response["DevSN"]
    registry = er.async_get(hass)

    device = _battery_device(hass, serial)
    assert device is not None
    assert device.model == "LUX-E-48250LG03"
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_rated_capacity") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_rated_energy") is None


async def test_bank_sensors_registered_but_disabled_on_a_parallel_bank(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    await _setup(hass, sample_response)

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_bank_soc")
    assert entity_id is not None
    assert registry.entities[entity_id].disabled is True


async def test_bank_current_follows_the_sign_convention(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", DOMAIN, f"{serial}_bank_current", disabled_by=None)
    registry.async_get_or_create("sensor", DOMAIN, f"{serial}_bank_power", disabled_by=None)
    await _setup(hass, sample_response)

    # Charging, so negative by default like the pack's own current and power.
    for key, expected in (("bank_current", -56.6), ("bank_power", -3056.4)):
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_{key}")
        assert entity_id is not None
        state = hass.states.get(entity_id)
        assert state is not None
        assert float(state.state) == expected


async def test_bank_sensors_skipped_on_a_single_pack(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    await _setup(hass, {**sample_response, "BMSpara": [[1, 2]]})

    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_bank_soc") is None
    assert registry.async_get_entity_id("sensor", DOMAIN, f"{serial}_soc") is not None


async def test_bank_sensors_survive_a_reload_while_the_bank_is_short_a_pack(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    serial = sample_response["DevSN"]
    registry = er.async_get(hass)
    entity_id = registry.async_get_or_create(
        "sensor", DOMAIN, f"{serial}_bank_soc", disabled_by=None
    ).entity_id
    entry = await _setup(hass, sample_response)
    assert hass.states.get(entity_id).state == "96.0"

    with (
        patch(API_PATH, AsyncMock(return_value={**sample_response, "BMSpara": [[1, 2]]})),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 0})),
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert registry.async_get(entity_id) is not None
    assert hass.states.get(entity_id).state == "unknown"

    # The next poll with the bank complete again brings the value back, without a reload.
    with patch(API_PATH, AsyncMock(return_value=sample_response)):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "96.0"


async def test_wifi_signal_sensor(hass: HomeAssistant, sample_response: dict[str, Any]) -> None:
    unique_id = f"{sample_response['DevSN']}_wifi_signal"
    registry = er.async_get(hass)

    # No "rssi" in the reply: not created.
    entry = await _setup(hass, sample_response)
    assert registry.async_get_entity_id("sensor", DOMAIN, unique_id) is None

    async def reload(date_info: dict[str, Any] | None) -> None:
        with (
            patch(API_PATH, AsyncMock(return_value=sample_response)),
            patch(DATE_INFO_PATH, AsyncMock(return_value=date_info)),
        ):
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()

    await reload({"timeZMin": 60, "rssi": -81})
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    assert entity_id is not None
    assert registry.entities[entity_id].disabled is True

    registry.async_update_entity(entity_id, disabled_by=None)
    await reload({"timeZMin": 60, "rssi": -81})
    assert hass.states.get(entity_id).state == "-81"

    # One failed query at startup must not remove an entity the user enabled.
    await reload(None)
    assert hass.states.get(entity_id).state == "unknown"
