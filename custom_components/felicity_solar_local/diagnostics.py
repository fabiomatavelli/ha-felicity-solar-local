"""Diagnostics support for Felicity Solar Local."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import FelicityLocalConfigEntry
from .const import CONF_HOST, CONF_MAC
from .models import CATALOG_VERSION, lookup_model
from .profiles import firmware_version

# "DevSN"/"wifiSN" are the raw payload keys, "InvSN" the inverter serial the basic-info
# query can carry (issue #64); "serial_number" is the parsed alias
# profiles.parse_common() derives from "DevSN". Diagnostics get pasted into public
# issue threads, so every spelling of the serial has to be covered.
TO_REDACT = {CONF_HOST, CONF_MAC, "DevSN", "wifiSN", "InvSN", "serial_number"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FelicityLocalConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    serial = coordinator.data.raw.get("DevSN")
    catalog = lookup_model(coordinator.data.raw)

    return {
        "entry_data": async_redact_data(dict(entry.data), TO_REDACT),
        "entry_options": dict(entry.options),
        # Up front so a diagnostics file attached to a profile request identifies the
        # model on its own, without digging through raw_data.
        "device_type": coordinator.data.raw.get("Type"),
        "device_subtype": coordinator.data.raw.get("SubType"),
        "profile_matched": not coordinator.data.profile.is_generic,
        "profile": coordinator.data.profile.name,
        "profile_confidence": coordinator.data.profile.confidence,
        # The serial's first 10 digits are the model's product code, not the unit's identity,
        # so they stay visible to check the catalog match; the rest of the serial is redacted.
        "product_code": serial[:10] if isinstance(serial, str) else None,
        "catalog_model": catalog._asdict() if catalog else None,
        "catalog_version": CATALOG_VERSION,
        # Firmware versions help map which firmware sends which fields (e.g. BmsCnt,
        # issue #58).
        "firmware_version": firmware_version(coordinator.basic_info),
        "basic_info": async_redact_data(coordinator.basic_info or {}, TO_REDACT),
        "parsed_data": async_redact_data(coordinator.data.data, TO_REDACT),
        "raw_data": async_redact_data(coordinator.data.raw, TO_REDACT),
    }
