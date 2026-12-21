"""Sensor platform for Felicity Solar Local."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FelicityLocalConfigEntry
from .const import (
    CONF_ENABLE_RAW_DATA_SENSOR,
    CONF_MAC,
    DEFAULT_ENABLE_RAW_DATA_SENSOR,
    DOMAIN,
)
from .coordinator import FelicityLocalCoordinator
from .profiles import BANK_KEYS, FIRMWARE_DEPENDENT_SENSORS, firmware_version

RAW_DATA_DESCRIPTION = SensorEntityDescription(
    key="raw_data",
    translation_key="raw_data",
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FelicityLocalConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Felicity Solar Local sensors for a config entry."""
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    device_id = _device_id(coordinator)

    # The serial number was a sensor up to 1.15.0; it's on the device page now.
    if stale := registry.async_get_entity_id("sensor", DOMAIN, f"{device_id}_serial_number"):
        registry.async_remove(stale)

    entities: list[SensorEntity] = []
    for description in coordinator.data.profile.sensors:
        if (
            description.key in FIRMWARE_DEPENDENT_SENSORS
            and coordinator.data.data.get(description.key) is None
        ):
            # This battery's firmware doesn't send the field, so the entity would only
            # ever read "unknown". Also drop one left registered by an earlier version of
            # the integration; it comes back on reload once a firmware update adds the field.
            registered = registry.async_get_entity_id(
                "sensor", DOMAIN, f"{device_id}_{description.key}"
            )
            # A bank can be short a pack for a while (maintenance, a loose comms cable, a
            # rebooting BMS), so a known bank sensor stays and reads "unknown" until it's back.
            # Likewise the WiFi signal, whose separate query can fail once at startup.
            if registered is None or description.key not in (*BANK_KEYS, "wifi_signal"):
                if registered is not None:
                    registry.async_remove(registered)
                continue
        entities.append(FelicitySensor(coordinator, description))

    if entry.options.get(CONF_ENABLE_RAW_DATA_SENSOR, DEFAULT_ENABLE_RAW_DATA_SENSOR):
        entities.append(FelicityRawDataSensor(coordinator))

    async_add_entities(entities)


def _device_id(coordinator: FelicityLocalCoordinator) -> str:
    """Stable per-battery id: the serial number, or host:port if the battery hides it."""
    return coordinator.data.data.get("serial_number") or (f"{coordinator.host}:{coordinator.port}")


class FelicityBaseEntity(CoordinatorEntity[FelicityLocalCoordinator]):
    """Shared device info for all entities of one battery."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FelicityLocalCoordinator) -> None:
        super().__init__(coordinator)
        device_id = _device_id(coordinator)
        self._device_id = device_id
        raw = coordinator.data.raw
        type_code, subtype_code = raw.get("Type"), raw.get("SubType")
        # Only known once Home Assistant has seen the battery through DHCP discovery.
        mac = coordinator.config_entry.data.get(CONF_MAC)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            connections={(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
            name=f"Felicity Solar Battery {device_id}",
            manufacturer="Felicity Solar",
            # The exact model from the serial's product code (models.py), else the profile's.
            model=coordinator.data.data.get("model") or coordinator.data.profile.name,
            # The codes that pick the profile, written as in the README's model table.
            model_id=(
                None
                if type_code is None or subtype_code is None
                else f"{type_code} / {subtype_code}"
            ),
            sw_version=firmware_version(coordinator.basic_info),
            serial_number=coordinator.data.data.get("serial_number"),
        )


class FelicitySensor(FelicityBaseEntity, SensorEntity):
    """A single mapped sensor value from the battery's profile."""

    def __init__(
        self,
        coordinator: FelicityLocalCoordinator,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{self._device_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        return self.coordinator.data.data.get(self.entity_description.key)


class FelicityRawDataSensor(FelicityBaseEntity, SensorEntity):
    """Diagnostic sensor exposing the full raw device payload as attributes.

    Ensures no field is ever silently lost, even for fields the active profile doesn't
    map to a dedicated sensor, and regardless of whether the profile is "verified" or
    "best_effort" for this particular battery model.
    """

    entity_description = RAW_DATA_DESCRIPTION

    def __init__(self, coordinator: FelicityLocalCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._device_id}_raw_data"

    @property
    def native_value(self) -> str:
        return datetime.now(UTC).isoformat()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "profile": self.coordinator.data.profile.name,
            "profile_confidence": self.coordinator.data.profile.confidence,
            "raw": self.coordinator.data.raw,
        }
