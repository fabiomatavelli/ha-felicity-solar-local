"""Binary sensor platform for Felicity Solar Local."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FelicityLocalConfigEntry
from .coordinator import FelicityLocalCoordinator
from .sensor import FelicityBaseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FelicityLocalConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the problem sensor, unless the device reports no fault codes at all."""
    sensor = FelicityProblemSensor(entry.runtime_data)
    if sensor.is_on is not None:
        async_add_entities([sensor])


class FelicityProblemSensor(FelicityBaseEntity, BinarySensorEntity):
    """On while the battery or its BMS reports a fault code.

    Warning codes are left out: what they mean isn't known, and the FLA24100 and
    LUX-Y-48300LG01 payloads in tests/fixtures both carry a 4 with no fault.
    """

    # No translation_key: Home Assistant names and translates it from the device class.
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: FelicityLocalCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._device_id}_problem"

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data.data
        codes = [code for key in ("fault", "bms_fault") if (code := data.get(key)) is not None]
        return any(codes) if codes else None
