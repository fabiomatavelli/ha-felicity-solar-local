"""Tests for the Felicity Solar Local config and options flows."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
from fnmatch import fnmatch
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.felicity_solar_local.api import (
    FelicityConnectionError,
    FelicityProtocolError,
    FelicityTimeoutError,
)
from custom_components.felicity_solar_local.const import (
    CONF_ENABLE_RAW_DATA_SENSOR,
    CONF_HOST,
    CONF_INVERT_CURRENT_SIGN,
    CONF_MAC,
    CONF_PERSISTENT_CONNECTION,
    CONF_PORT,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)

pytestmark = pytest.mark.asyncio

API_PATH = "custom_components.felicity_solar_local.config_flow.FelicityLocalClient.async_get_data"
DATE_INFO_PATH = (
    "custom_components.felicity_solar_local.config_flow.FelicityLocalClient.async_get_date_info"
)


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Keep the reload that follows saved options off the network."""
    with patch(
        "custom_components.felicity_solar_local.async_setup_entry", AsyncMock(return_value=True)
    ) as mock:
        yield mock


async def test_user_flow_success(hass: HomeAssistant, sample_response: dict[str, Any]) -> None:
    # CREATE_ENTRY triggers a real async_setup_entry, which spins up a coordinator that
    # polls immediately - FelicityLocalClient is the same class regardless of which
    # module imported it, so this also covers the coordinator's client.
    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.50", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: "192.168.1.50", CONF_PORT: 53970}
    assert sample_response["DevSN"] in result["title"]


@pytest.mark.parametrize(
    ("exception", "expected_error"),
    [
        (FelicityConnectionError("boom"), "cannot_connect"),
        (FelicityTimeoutError("boom"), "timeout"),
        (FelicityProtocolError("boom"), "invalid_response"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, exception: Exception, expected_error: str
) -> None:
    with patch(API_PATH, AsyncMock(side_effect=exception)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.50", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}


async def test_user_flow_aborts_for_inverter(
    hass: HomeAssistant, inverter_type81_response: dict[str, Any]
) -> None:
    with patch(API_PATH, AsyncMock(return_value=inverter_type81_response)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.50", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_a_battery"
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_user_flow_aborts_on_duplicate(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    existing.add_to_hass(hass)

    with patch(API_PATH, AsyncMock(return_value=sample_response)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.50", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


DHCP_INFO = DhcpServiceInfo(
    ip="192.168.1.50", hostname="fls_bl602-abcdef", macaddress="aabbccabcdef"
)
MAC = "aa:bb:cc:ab:cd:ef"


@pytest.mark.parametrize(
    # The second name was seen on modules with WiFi firmware 2.19.
    "hostname",
    ["FLS_BL602-abcdef", "Bouffalolab_BL602-abcdef"],
)
async def test_manifest_matches_wifi_module_hostnames(hass: HomeAssistant, hostname: str) -> None:
    matchers = (await async_get_integration(hass, DOMAIN)).dhcp
    assert matchers is not None
    assert any(fnmatch(hostname.lower(), matcher["hostname"]) for matcher in matchers)


async def test_dhcp_flow_success(hass: HomeAssistant, sample_response: dict[str, Any]) -> None:
    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "discovery_confirm"
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: "192.168.1.50", CONF_PORT: 53970, CONF_MAC: MAC}
    assert result["result"].unique_id == sample_response["DevSN"]


async def test_dhcp_flow_updates_host_of_known_battery(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.99", CONF_PORT: 53970},
    )
    existing.add_to_hass(hass)

    with patch(API_PATH, AsyncMock(return_value=sample_response)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert existing.data == {CONF_HOST: "192.168.1.50", CONF_PORT: 53970, CONF_MAC: MAC}


async def test_dhcp_flow_adds_mac_to_running_battery(
    hass: HomeAssistant, sample_response: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    # Set up by IP, so without a MAC. The running coordinator already knows which battery
    # answers there: no second connection may be opened to find out.
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
        patch(
            "custom_components.felicity_solar_local.config_flow.FelicityLocalConfigFlow._async_validate"
        ) as probe,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )
        await hass.async_block_till_done()

    assert result["reason"] == "already_configured"
    probe.assert_not_called()
    assert entry.data[CONF_MAC] == MAC
    # Reloaded by the flow, so the device has it without a restart.
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.connections == {(dr.CONNECTION_NETWORK_MAC, MAC)}
    assert "has an update listener" not in caplog.text


async def test_dhcp_flow_keeps_mac_off_battery_that_lost_its_address(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # Another battery took the address after the entry's last poll.
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)) as get_data,
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        get_data.return_value = {**sample_response, "DevSN": "another-serial"}
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )
        await hass.async_block_till_done()

    assert result["reason"] == "already_configured"
    assert CONF_MAC not in entry.data


async def test_dhcp_flow_does_not_rediscover_known_host_without_serial(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # Moved to this address by a reconfigure, so its unique ID still has the old one.
    no_serial = {k: v for k, v in sample_response.items() if k != "DevSN"}
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="192.168.1.99:53970",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    ).add_to_hass(hass)

    with patch(API_PATH, AsyncMock(return_value=no_serial)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_dhcp_flow_skips_probe_for_known_host_and_mac(hass: HomeAssistant) -> None:
    MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970, CONF_MAC: MAC}
    ).add_to_hass(hass)

    with patch(API_PATH, AsyncMock()) as get_data:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    get_data.assert_not_called()


@pytest.mark.parametrize(
    ("api_mock", "reason"),
    [
        (AsyncMock(side_effect=FelicityConnectionError("boom")), "cannot_connect"),
        (AsyncMock(side_effect=FelicityTimeoutError("boom")), "cannot_connect"),
        ("inverter", "not_a_battery"),
    ],
)
async def test_dhcp_flow_aborts(
    hass: HomeAssistant,
    inverter_type81_response: dict[str, Any],
    api_mock: AsyncMock | str,
    reason: str,
) -> None:
    if api_mock == "inverter":
        api_mock = AsyncMock(return_value=inverter_type81_response)
    with patch(API_PATH, api_mock):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_DHCP}, data=DHCP_INFO
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_reconfigure_flow_success(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # A successful reconfigure re-validates the new address, confirms it's still the
    # same battery (matching serial), updates the entry data and reloads it.
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
    ):
        result = await entry.start_reconfigure_flow(hass)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "reconfigure"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}


@pytest.mark.parametrize(
    ("exception", "expected_error"),
    [
        (FelicityConnectionError("boom"), "cannot_connect"),
        (FelicityTimeoutError("boom"), "timeout"),
        (FelicityProtocolError("boom"), "invalid_response"),
    ],
)
async def test_reconfigure_flow_errors(
    hass: HomeAssistant,
    sample_response: dict[str, Any],
    exception: Exception,
    expected_error: str,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with patch(API_PATH, AsyncMock(side_effect=exception)):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected_error}
    # The original address is kept on error.
    assert entry.data[CONF_HOST] == "192.168.1.50"


async def test_reconfigure_flow_allows_host_change_without_serial(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # A battery that reports no serial can only be identified by its address, so
    # the identity check is skipped and a host change must still go through.
    no_serial = {k: v for k, v in sample_response.items() if k != "DevSN"}
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="192.168.1.50:53970",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=no_serial)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
    ):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}


async def test_reconfigure_flow_aborts_for_wrong_device(
    hass: HomeAssistant, sample_response: dict[str, Any]
) -> None:
    # Pointing the entry at a different battery (serial mismatch) is refused.
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="a-different-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with patch(API_PATH, AsyncMock(return_value=sample_response)):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.data[CONF_HOST] == "192.168.1.50"


async def test_reconfigure_flow_aborts_for_inverter(
    hass: HomeAssistant,
    sample_response: dict[str, Any],
    inverter_type81_response: dict[str, Any],
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with patch(API_PATH, AsyncMock(return_value=inverter_type81_response)):
        result = await entry.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_a_battery"
    assert entry.data[CONF_HOST] == "192.168.1.50"


async def test_changes_to_a_running_battery_reload_it_once(
    hass: HomeAssistant, sample_response: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=sample_response["DevSN"],
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    with (
        patch(API_PATH, AsyncMock(return_value=sample_response)),
        patch(DATE_INFO_PATH, AsyncMock(return_value=None)),
        patch.object(
            hass.config_entries, "async_unload", wraps=hass.config_entries.async_unload
        ) as unload,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await entry.start_reconfigure_flow(hass)
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_HOST: "192.168.1.99", CONF_PORT: 53970}
        )
        await hass.async_block_till_done()
        assert unload.call_count == 1
        assert entry.runtime_data.host == "192.168.1.99"

        result = await hass.config_entries.options.async_init(entry.entry_id)
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                CONF_UPDATE_INTERVAL: 60,
                CONF_PERSISTENT_CONNECTION: True,
                CONF_ENABLE_RAW_DATA_SENSOR: False,
                CONF_INVERT_CURRENT_SIGN: True,
            },
        )
        await hass.async_block_till_done()
        assert unload.call_count == 2
        assert entry.runtime_data.update_interval == timedelta(seconds=60)

    assert "has an update listener" not in caplog.text


@pytest.mark.usefixtures("mock_setup_entry")
async def test_options_flow_updates_interval(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 60,
            CONF_PERSISTENT_CONNECTION: False,
            CONF_ENABLE_RAW_DATA_SENSOR: False,
            CONF_INVERT_CURRENT_SIGN: True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_UPDATE_INTERVAL: 60,
        CONF_PERSISTENT_CONNECTION: False,
        CONF_ENABLE_RAW_DATA_SENSOR: False,
        CONF_INVERT_CURRENT_SIGN: True,
    }


async def test_options_flow_rejects_low_interval_in_one_shot_mode(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 5,
            CONF_PERSISTENT_CONNECTION: False,
            CONF_ENABLE_RAW_DATA_SENSOR: False,
            CONF_INVERT_CURRENT_SIGN: True,
        },
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "interval_too_low_for_one_shot"}


@pytest.mark.usefixtures("mock_setup_entry")
async def test_options_flow_allows_low_interval_when_persistent(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 5,
            CONF_PERSISTENT_CONNECTION: True,
            CONF_ENABLE_RAW_DATA_SENSOR: False,
            CONF_INVERT_CURRENT_SIGN: True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_UPDATE_INTERVAL: 5,
        CONF_PERSISTENT_CONNECTION: True,
        CONF_ENABLE_RAW_DATA_SENSOR: False,
        CONF_INVERT_CURRENT_SIGN: True,
    }


@pytest.mark.usefixtures("mock_setup_entry")
async def test_options_flow_enables_raw_data_sensor(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 5,
            CONF_PERSISTENT_CONNECTION: True,
            CONF_ENABLE_RAW_DATA_SENSOR: True,
            CONF_INVERT_CURRENT_SIGN: True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_ENABLE_RAW_DATA_SENSOR] is True


@pytest.mark.usefixtures("mock_setup_entry")
async def test_options_flow_disables_invert_current_sign(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 5,
            CONF_PERSISTENT_CONNECTION: True,
            CONF_ENABLE_RAW_DATA_SENSOR: False,
            CONF_INVERT_CURRENT_SIGN: False,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_INVERT_CURRENT_SIGN] is False


async def test_options_flow_defaults_to_persistent_five_seconds(
    hass: HomeAssistant,
) -> None:
    # Locks in the "new install picks up 5s/persistent automatically" behavior: a fresh
    # entry (no options set yet) must show these as the form's defaults.
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="test-serial",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 53970},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    defaults = {key.schema: key.default() for key in result["data_schema"].schema}
    assert defaults[CONF_PERSISTENT_CONNECTION] is True
    assert defaults[CONF_UPDATE_INTERVAL] == 5
    assert defaults[CONF_ENABLE_RAW_DATA_SENSOR] is False
    assert defaults[CONF_INVERT_CURRENT_SIGN] is True
