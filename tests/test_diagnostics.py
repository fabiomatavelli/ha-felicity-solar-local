"""Diagnostics must not leak the device serial or the host address."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.diagnostics import REDACTED
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.felicity_solar_local.const import CONF_HOST, CONF_MAC, CONF_PORT, DOMAIN
from custom_components.felicity_solar_local.diagnostics import (
    async_get_config_entry_diagnostics,
)

pytestmark = pytest.mark.asyncio

API_PATH = "custom_components.felicity_solar_local.coordinator.FelicityLocalClient.async_get_data"
DATE_INFO_PATH = (
    "custom_components.felicity_solar_local.coordinator.FelicityLocalClient.async_get_date_info"
)


async def _setup_entry(hass: HomeAssistant, sample_response: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970, CONF_MAC: "aa:bb:cc:ab:cd:ef"},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value={"timeZMin": 60})),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    return entry


async def test_diagnostics_redacts_serial_in_every_section(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    """The serial appears in raw_data as DevSN and in parsed_data as serial_number."""
    serial = sample_response["DevSN"]
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["raw_data"]["DevSN"] == REDACTED
    assert diagnostics["parsed_data"]["serial_number"] == REDACTED
    assert serial not in str(diagnostics)


async def test_diagnostics_redacts_host_and_mac(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry_data"][CONF_HOST] == REDACTED
    assert "192.168.1.50" not in str(diagnostics)
    assert diagnostics["entry_data"][CONF_MAC] == REDACTED
    assert "aa:bb:cc:ab:cd:ef" not in str(diagnostics)


async def test_diagnostics_keeps_non_sensitive_readings(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    """Redaction must not gut the payload the diagnostics exist to show."""
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["parsed_data"]["voltage"] == 54.04
    assert diagnostics["parsed_data"]["soc"] is not None
    assert diagnostics["profile_confidence"] == "verified"


async def test_diagnostics_identifies_model_up_front(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    """A diagnostics file attached to a profile request must say which model it is."""
    entry = await _setup_entry(hass, {**sample_response, "SubType": 9999})

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["device_type"] == sample_response["Type"]
    assert diagnostics["device_subtype"] == 9999
    assert diagnostics["profile_matched"] is False


async def test_diagnostics_profile_matched_for_known_model(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["profile_matched"] is True


async def test_diagnostics_include_firmware_versions(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["firmware_version"] == "M1 203, M2 8, WiFi 2.10"
    assert diagnostics["basic_info"]["M1SwVer"] == 203
    assert diagnostics["basic_info"]["DevSN"] == REDACTED
    assert diagnostics["basic_info"]["wifiSN"] == REDACTED


async def test_diagnostics_redact_inverter_serial_in_basic_info(
    hass: HomeAssistant,
    sample_response: dict[str, Any],
    basic_info_response: dict[str, Any],
    mock_basic_info: AsyncMock,
) -> None:
    """Inverters report their own serial as InvSN in basic info (issue #64)."""
    mock_basic_info.return_value = {**basic_info_response, "InvSN": "INV-TEST-SERIAL"}
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["basic_info"]["InvSN"] == REDACTED
    assert "INV-TEST-SERIAL" not in str(diagnostics)


async def test_diagnostics_reports_product_code_and_catalog_model(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    entry = await _setup_entry(hass, sample_response)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["product_code"] == "0757048314"
    assert diagnostics["catalog_model"]["model"] == "FLB48314TG1-H"
    assert diagnostics["catalog_version"]
    # Only the product code is visible: every full spelling of the serial stays redacted.
    assert sample_response["DevSN"] not in json.dumps(diagnostics, default=str)
