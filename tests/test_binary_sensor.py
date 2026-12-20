"""Tests for the problem binary sensor."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.felicity_solar_local.const import CONF_HOST, CONF_PORT, DOMAIN

pytestmark = pytest.mark.asyncio

CLIENT = "custom_components.felicity_solar_local.coordinator.FelicityLocalClient"


async def _problem_state(hass: HomeAssistant, response: dict[str, Any]) -> State | None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)
    with (
        patch(f"{CLIENT}.async_get_data", AsyncMock(return_value=response)),
        patch(f"{CLIENT}.async_get_timezone_offset_minutes", AsyncMock(return_value=60)),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    entity_id = er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{response['DevSN']}_problem"
    )
    return hass.states.get(entity_id) if entity_id else None


@pytest.mark.parametrize(
    ("codes", "expected"),
    [
        ({}, "off"),
        ({"Bfault": 4}, "on"),
        ({"BBfault": 1}, "on"),
        ({"Bwarn": 4, "BBwarn": 4}, "off"),  # seen on packs with no fault
        ({"Bfault": 65535}, "off"),  # "no data" sentinel, with BBfault still at 0
    ],
)
async def test_problem_follows_the_fault_codes(
    hass: HomeAssistant, sample_response: dict[str, Any], codes: dict[str, int], expected: str
) -> None:
    state = await _problem_state(hass, {**sample_response, **codes})
    assert state is not None
    assert state.state == expected
    assert state.attributes["device_class"] == "problem"
    assert state.name.endswith(" Problem")


async def test_no_problem_sensor_without_fault_codes(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    response = {k: v for k, v in sample_response.items() if k not in ("Bfault", "BBfault")}
    assert await _problem_state(hass, response) is None
