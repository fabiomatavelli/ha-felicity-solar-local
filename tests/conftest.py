"""Shared pytest fixtures for the Felicity Solar Local test suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Make custom_components discoverable in every test."""


BASIC_INFO_PATH = (
    "custom_components.felicity_solar_local.coordinator.FelicityLocalClient.async_get_basic_info"
)


@pytest.fixture
def basic_info_response() -> dict[str, Any]:
    """Raw ``get dev basice infor`` JSON captured live from a Felicity Solar FLB48314TG1-H."""
    path = Path(__file__).parent / "fixtures" / "basic_info_response.json"
    return json.loads(path.read_text())


@pytest.fixture(autouse=True)
def mock_basic_info(request: pytest.FixtureRequest, basic_info_response: dict[str, Any]) -> Any:
    """Answer the coordinator's one-off firmware query so no test hits the network.

    test_api.py exercises the real client against a fake server, so it's left alone there.
    """
    if request.module.__name__.endswith("test_api"):
        yield None
        return
    with patch(BASIC_INFO_PATH, AsyncMock(return_value=basic_info_response)) as mock:
        yield mock


@pytest.fixture
def sample_response() -> dict[str, Any]:
    """Raw device JSON captured live from a Felicity Solar FLB48314TG1-H.

    Captured on WiFi module firmware 2.10, which doesn't send BmsCnt (cycle count).
    """
    path = Path(__file__).parent / "fixtures" / "sample_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def flb48314tg1_h_wifi_2_19_response() -> dict[str, Any]:
    """The same FLB48314TG1-H after Felicity updated its WiFi module to firmware 2.19.

    The BMS firmware didn't change (M1 203, M2 8), but the payload gained BmsCnt, mosTem
    and workM: whether the cycle count shows up depends on the WiFi module's firmware.
    """
    path = Path(__file__).parent / "fixtures" / "flb48314tg1_h_wifi_2_19_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def fla24100_response() -> dict[str, Any]:
    """Raw device JSON captured live from a Felicity Solar FLA24100."""
    path = Path(__file__).parent / "fixtures" / "fla24100_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def fla24460_eu_response() -> dict[str, Any]:
    """Raw device JSON reported by an FLA24460-EU (see issue #103)."""
    path = Path(__file__).parent / "fixtures" / "fla24460_eu_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def fla48171_eu_response() -> dict[str, Any]:
    """Raw device JSON reported by a FLA48171-EU (see issue #69)."""
    path = Path(__file__).parent / "fixtures" / "fla48171_eu_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def fla48300_response() -> dict[str, Any]:
    """Raw device JSON reported by a Felicity Solar LUX-Y-48300LG01 (FLA48300, see issue #42).

    The FLA48280-EU (#132) shares this profile.

    The serial numbers are placeholders, not the reporter's real ones.
    """
    path = Path(__file__).parent / "fixtures" / "fla48300_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def fla48460tg2_response() -> dict[str, Any]:
    """Raw device JSON reported by a Felicity Solar FLA48460TG2-EU/GT2 (see issue #50)."""
    path = Path(__file__).parent / "fixtures" / "fla48460tg2_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def flh48100ug1_response() -> dict[str, Any]:
    """Raw device JSON reported by a 5-module FLH48100UG1 HV stack (see PR #108)."""
    path = Path(__file__).parent / "fixtures" / "flh48100ug1_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def flh48100ug2_response() -> dict[str, Any]:
    """Raw device JSON reported by a 6-module FLH48100UG2 HV stack (see issue #168)."""
    path = Path(__file__).parent / "fixtures" / "flh48100ug2_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def lux_e_48100lg03_response() -> dict[str, Any]:
    """Raw device JSON reported by a LUX-E-48100LG03 (see issue #59); the FLB48100WG1-H (#118) shares this profile."""
    path = Path(__file__).parent / "fixtures" / "lux_e_48100lg03_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def lux_e_48250lg03_response() -> dict[str, Any]:
    """Raw device JSON reported by a LUX-E-48250LG03 (see issue #73); the FLA48200-P (#129) shares this profile."""
    path = Path(__file__).parent / "fixtures" / "lux_e_48250lg03_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def lux_x_96050hg01_response() -> dict[str, Any]:
    """Raw device JSON reported by a 12-module LUX-X-96050HG01 HV stack (see issue #122)."""
    path = Path(__file__).parent / "fixtures" / "lux_x_96050hg01_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def lux_y_48100hg01_response() -> dict[str, Any]:
    """Raw device JSON reported by a 12-module LUX-Y-48100HG01 HV stack (see issue #167)."""
    path = Path(__file__).parent / "fixtures" / "lux_y_48100hg01_response.json"
    return json.loads(path.read_text())


@pytest.fixture
def inverter_type81_response() -> dict[str, Any]:
    """Raw JSON from a Felicity three-phase hybrid *inverter* on port 53970 (see issue #64)."""
    path = Path(__file__).parent / "fixtures" / "inverter_type81_response.json"
    return json.loads(path.read_text())
