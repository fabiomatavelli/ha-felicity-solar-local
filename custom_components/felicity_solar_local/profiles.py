"""Battery model profiles: field mapping/scaling per Felicity Solar battery model.

The local WiFi protocol (see api.py) returns the same *shape* of JSON across the Felicity
battery family, but exact scaling/meaning is only trusted once verified against real hardware.
The reference model is the FLB48314TG1-H (Type=112, SubType=7353), cross-checked
field-by-field against the same battery's readings from Felicity's cloud API; every other
verified model, with the issue it was reported in and its caveats, is listed in
docs/verified-profiles.md.

Profiles are looked up by the device's self-reported ``Type``/``SubType`` codes, so adding
support for another verified model later is a matter of adding one more ``BatteryProfile``
to ``PROFILES`` - no changes needed in coordinator.py or sensor.py. A profile covers every
model that shares its ``Type``/``SubType``; the exact model and its nameplate rating come from
the serial number instead (see models.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any

import homeassistant.util.dt as dt_util
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.helpers.entity import EntityCategory

from .models import lookup_model

# Sentinel values the firmware uses to mean "this channel is not populated".
# -1 is not one of them: signed fields use it for a real -0.1 A or -0.1 °C (issue #129).
_SENTINELS = (None, 65535, 32767)

CELL_COUNT = 16


def _path(data: dict[str, Any], key: str, row: int, col: int) -> Any:
    """Safely pull data[key][row][col], returning None if missing/short/wrong shape."""
    try:
        value = data[key][row][col]
    except KeyError, IndexError, TypeError:
        return None
    return None if value in _SENTINELS else value


def _cell_number(data: dict[str, Any], col: int) -> int | None:
    """1-based cell number from BMaxMin[1][col], matching the cell_N_voltage sensors.

    The battery reports the max/min cell as a 0-based index into BatcelList.
    """
    value = _path(data, "BMaxMin", 1, col)
    return None if value is None else value + 1


def _scaled(data: dict[str, Any], key: str, row: int, col: int, divisor: float) -> float | None:
    value = _path(data, key, row, col)
    if value is None:
        return None
    return round(value / divisor, 3)


def _raw(data: dict[str, Any], key: str) -> Any:
    value = data.get(key)
    return None if value in _SENTINELS else value


# Values of the whole parallel bank, as every pack in it reports them (see _bank_values()).
BANK_KEYS = (
    "bank_pack_count",
    "bank_soc",
    "bank_voltage",
    "bank_current",
    "bank_power",
    "bank_temperature_max",
    "bank_temperature_min",
    "bank_charge_current_limit",
    "bank_discharge_current_limit",
)

# Sensors backed by a field only some firmware versions send (see parse_common()), by a
# module slot only some HV stack sizes fill (see parse_lux_y_48100hg01()), by a catalog
# match on the serial number (see models.py, and _heating_state()), or by a bank of at least
# two packs (see _bank_values()). sensor.py only creates these when the first
# reading actually carries a value, rather than leaving an entity stuck at "unknown" forever
# on a battery that never reports it. Module 1 always exists.
FIRMWARE_DEPENDENT_SENSORS = frozenset(
    {
        "cycle_count",
        "heating_state",
        "rated_capacity",
        "rated_energy",
        "wifi_signal",
        *BANK_KEYS,
        *(f"hv_module_{i}_voltage" for i in range(2, 17)),
    }
)


# Bstate bitmask flags.
_BSTATE_DISCHARGING_BIT = 1 << 12
_BSTATE_CHARGING_BIT = 1 << 13
_BSTATE_HEATING_BIT = 1 << 14
# Product codes (DevSN prefixes) of the self-heating packs, e.g. the FLB48314TG1-H: the
# Fsolar app only shows the heating status for these, so other packs get no heating sensor.
_HEATED_PRODUCT_CODES = ("0756", "0757")


def _charging_state(bstate: Any) -> str | None:
    """Decode charging/discharging/standby from the Bstate bitmask register.

    Bit 13 set -> charging. Bit 12 set (with bit 13 clear) -> discharging. Neither set ->
    standby. Returns None if Bstate itself is missing/sentinel (see _raw()).
    """
    if not isinstance(bstate, int):
        return None
    if bstate & _BSTATE_CHARGING_BIT:
        return "charging"
    if bstate & _BSTATE_DISCHARGING_BIT:
        return "discharging"
    return "standby"


def _heating_state(raw: dict[str, Any], bstate: Any) -> str | None:
    """Decode the pack heater from Bstate bit 14, as the Fsolar app does.

    Only for Type 112 packs whose product code is a self-heating model; None otherwise, or
    if Bstate itself is missing/sentinel. Type 119 stacks report heating elsewhere.
    """
    serial = raw.get("DevSN")
    if (
        raw.get("Type") != 112
        or not isinstance(serial, str)
        or not serial.startswith(_HEATED_PRODUCT_CODES)
        or not isinstance(bstate, int)
    ):
        return None
    return "heating" if bstate & _BSTATE_HEATING_BIT else "not_heating"


def _device_timestamp(raw: dict[str, Any]) -> datetime | None:
    """Parse the device's self-reported ``date`` field (``YYYYMMDDHHMMSS``, e.g.

    ``"20260712121556"``). The main query carries no timezone for this field, so the
    coordinator separately queries ``wifilocalMonitor:get Date`` every few minutes (not every poll)
    for the device's actual UTC offset (its ``timeZMin`` field) and merges it into
    ``raw`` as ``timeZMin`` before calling parse() - see coordinator.py. Falls back to
    Home Assistant's configured timezone if that offset isn't available (e.g. the
    separate query hasn't succeeded yet).
    """
    date_value = raw.get("date")
    if not isinstance(date_value, str) or len(date_value) != 14 or not date_value.isdigit():
        return None
    try:
        naive = datetime.strptime(date_value, "%Y%m%d%H%M%S")
    except ValueError:
        return None

    offset_minutes = raw.get("timeZMin")
    tzinfo = (
        timezone(timedelta(minutes=offset_minutes))
        if isinstance(offset_minutes, int)
        else dt_util.DEFAULT_TIME_ZONE
    )
    return naive.replace(tzinfo=tzinfo)


# Firmware version fields from the basic-info query (see const.BASIC_INFO_QUERY_COMMAND),
# with the label each gets in the device's software version. "version" is the WiFi
# module's own firmware; M1/M2/D are the device's firmware slots as the payload names them.
_FIRMWARE_FIELDS = (("M1SwVer", "M1"), ("M2SwVer", "M2"), ("DSwVer", "D"), ("version", "WiFi"))


def firmware_version(basic_info: dict[str, Any] | None) -> str | None:
    """Summarize the basic-info payload's firmware versions, e.g. ``M1 203, M2 8, WiFi 2.10``.

    Unpopulated slots (65535 etc.) are left out; None if no version is known at all.
    """
    if not basic_info:
        return None
    parts = [
        f"{label} {value}"
        for key, label in _FIRMWARE_FIELDS
        if (value := _raw(basic_info, key)) is not None and value != ""
    ]
    return ", ".join(parts) or None


def parse_common(raw: dict[str, Any]) -> dict[str, Any]:
    """Parse the fields verified against the FLB48314TG1-H.

    Primary sensors are sourced from this pack's own per-pack readings (the ``*List``
    fields, ``BLVolCu``, ``BMaxMin``) rather than the ``Batt``/``Batsoc``/``LVolCur``
    bank-level aggregates, which describe all packs in parallel together. Where those have
    been checked, parse_with_bank() adds them as separate bank values.

    Temperatures come from the first four ``BtemList`` slots, the pack's own probes, which
    matched the vendor app on every model cross-checked so far. ``BTemp`` is not used here: it
    is another bank-level aggregate. In every capture so far ``BTemp[0]`` holds
    the bank's max/min temperature (two packs at 23 and 24 °C both reported ``[240, 230]``),
    and ``BTemp[1]`` is not a temperature at all but where those extremes are (the pack's
    ``modID`` in the high byte, the probe in the low byte, e.g. 512 = pack 2, probe 0),
    which reads as a bogus 25.6 to 76.9 °C once scaled. Unpopulated ``BtemList`` slots hold
    the usual 32767/65535 sentinels, which ``_path`` already filters out.

    ``capacity`` (``BatsocList[0][2]``) is the capacity the BMS reports, not necessarily
    the nameplate rating. It matches the capacity class the ``SubType`` seems to encode
    (7353 -> 350 Ah, 7500 -> 500 Ah, 7204 -> 200 Ah, and likewise for 7100, 7250, 7300
    and 6100), which can be larger than the model's nameplate: the 314 Ah FLB48314TG1-H
    reports 350 Ah. There's no nameplate field in the payload: ``rated_capacity`` and
    ``rated_energy`` come from Felicity's catalog instead, by the serial's product code
    (see models.py), and so does ``model``, the exact model name.

    ``BmsCnt`` (charge cycle count) depends on the battery's WiFi module firmware, not the
    BMS's: the same FLB48314TG1-H pair (BMS M1 203, M2 8) left it out on WiFi 2.10 and sends
    it since Felicity updated the module to 2.19 (2026-12-14), and a pack on WiFi 2.15
    (M1 524, issue #58) left it out too. It was confirmed against the vendor app in issue
    #42. Without it, ``cycle_count`` parses as None rather than wrong - and see
    ``FIRMWARE_DEPENDENT_SENSORS``.
    """
    voltage = _scaled(raw, "BattList", 0, 0, 1000)
    current = _scaled(raw, "BattList", 1, 0, 10)
    bstate = _raw(raw, "Bstate")
    probes = [_scaled(raw, "BtemList", 0, i, 10) for i in range(4)]
    temperatures = [t for t in probes if t is not None]
    # On Type 119 the product code names the HV stack's control module, not the stack.
    catalog = lookup_model(raw) if raw.get("Type") == 112 else None

    data: dict[str, Any] = {
        "voltage": voltage,
        "current": current,
        "power": round(voltage * current, 2)
        if voltage is not None and current is not None
        else None,
        "charging_state": _charging_state(bstate),
        "heating_state": _heating_state(raw, bstate),
        "soc": _scaled(raw, "BatsocList", 0, 0, 100),
        "soh": _scaled(raw, "BatsocList", 0, 1, 10),
        "capacity": _scaled(raw, "BatsocList", 0, 2, 1000),
        "cycle_count": _raw(raw, "BmsCnt"),
        "max_cell_voltage": _scaled(raw, "BMaxMin", 0, 0, 1000),
        "min_cell_voltage": _scaled(raw, "BMaxMin", 0, 1, 1000),
        "max_cell_number": _cell_number(raw, 0),
        "min_cell_number": _cell_number(raw, 1),
        "temperature_1": probes[0],
        "temperature_2": probes[1],
        "temperature_3": probes[2],
        "temperature_4": probes[3],
        "temperature_max": max(temperatures) if temperatures else None,
        "temperature_min": min(temperatures) if temperatures else None,
        "charge_voltage_limit": _scaled(raw, "BLVolCu", 0, 0, 10),
        "discharge_voltage_limit": _scaled(raw, "BLVolCu", 0, 1, 10),
        "charge_current_limit": _scaled(raw, "BLVolCu", 1, 0, 10),
        "discharge_current_limit": _scaled(raw, "BLVolCu", 1, 1, 10),
        "serial_number": _raw(raw, "DevSN"),
        "model": catalog.model if catalog else None,
        "rated_capacity": catalog.rated_capacity if catalog else None,
        "rated_energy": catalog.rated_energy if catalog else None,
        "device_timestamp": _device_timestamp(raw),
        # Not in the main payload either: coordinator.py merges it in, like timeZMin.
        "wifi_signal": _raw(raw, "rssi"),
        "estate": _raw(raw, "Estate"),
        "state": bstate,
        "fault": _raw(raw, "Bfault"),
        "warning": _raw(raw, "Bwarn"),
        "bms_fault": _raw(raw, "BBfault"),
        "bms_warning": _raw(raw, "BBwarn"),
    }

    for i in range(CELL_COUNT):
        data[f"cell_{i + 1}_voltage"] = _scaled(raw, "BatcelList", 0, i, 1000)

    return data


def _bank_values(raw: dict[str, Any]) -> dict[str, Any]:
    """Parse the bank-level aggregates every pack in a parallel bank reports.

    All None unless ``BMSpara[0][0]`` (the app's "Series And Parallel Quantity") says the bank
    has at least two packs: on a single pack they only repeat the pack's own values.

    Checked on a live bank of four packs (WiFi 2.10), reading all four within a few seconds,
    30 times over: ``BTemp[0]`` was the highest and lowest of all the packs' own probes, the
    limits were the sum of the packs' own ``BLVolCu`` limits (but for one reading, taken while
    a limit changed), and ``Batt[1][0]`` is the bank's total current, typically within 1 A of
    the sum of the packs' own. Readings taken further apart differ more, as the load changes.
    Also matched on two packs each of SubType 7353 and 7500 (issue #50), both charging and
    discharging, and on four packs of SubType 7300 read within 0.15 s (issue #132).

    ``Batsoc`` is passed on as reported. It stays close to the average of the packs' own SOCs
    (75.0 to 75.7 % with the packs at 78/75/75/75 %, 17.5 % with both at 17 %), but the exact
    rule isn't known.
    """
    pack_count = _path(raw, "BMSpara", 0, 0)
    if type(pack_count) is not int or pack_count < 2:
        return dict.fromkeys(BANK_KEYS)

    voltage = _scaled(raw, "Batt", 0, 0, 1000)
    current = _scaled(raw, "Batt", 1, 0, 10)
    return {
        "bank_pack_count": pack_count,
        "bank_soc": _scaled(raw, "Batsoc", 0, 0, 100),
        "bank_voltage": voltage,
        "bank_current": current,
        "bank_power": round(voltage * current, 2)
        if voltage is not None and current is not None
        else None,
        "bank_temperature_max": _scaled(raw, "BTemp", 0, 0, 10),
        "bank_temperature_min": _scaled(raw, "BTemp", 0, 1, 10),
        "bank_charge_current_limit": _scaled(raw, "LVolCur", 1, 0, 10),
        "bank_discharge_current_limit": _scaled(raw, "LVolCur", 1, 1, 10),
    }


def parse_with_bank(raw: dict[str, Any]) -> dict[str, Any]:
    """parse_common() plus the bank values, for the SubTypes they've been checked on."""
    return {**parse_common(raw), **_bank_values(raw)}


_DIAGNOSTIC_INT_SENSORS: tuple[SensorEntityDescription, ...] = tuple(
    SensorEntityDescription(
        key=key,
        translation_key=key,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    )
    for key in ("estate", "state", "fault", "warning", "bms_fault", "bms_warning")
)

_COMMON_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="voltage",
        translation_key="voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
    ),
    SensorEntityDescription(
        key="current",
        translation_key="current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="power",
        translation_key="power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="charging_state",
        translation_key="charging_state",
        device_class=SensorDeviceClass.ENUM,
        options=["charging", "discharging", "standby"],
    ),
    SensorEntityDescription(
        key="heating_state",
        translation_key="heating_state",
        device_class=SensorDeviceClass.ENUM,
        options=["heating", "not_heating"],
    ),
    SensorEntityDescription(
        key="soc",
        translation_key="soc",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="soh",
        translation_key="soh",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="capacity",
        translation_key="capacity",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="rated_capacity",
        translation_key="rated_capacity",
        native_unit_of_measurement="Ah",
        # A nameplate constant: no state_class, so it doesn't fill long-term statistics.
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="rated_energy",
        translation_key="rated_energy",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="cycle_count",
        translation_key="cycle_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="max_cell_voltage",
        translation_key="max_cell_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="min_cell_voltage",
        translation_key="min_cell_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="max_cell_number",
        translation_key="max_cell_number",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="min_cell_number",
        translation_key="min_cell_number",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="temperature_max",
        translation_key="temperature_max",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="temperature_min",
        translation_key="temperature_min",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    *(
        SensorEntityDescription(
            key=f"temperature_{i + 1}",
            translation_key="temperature",
            translation_placeholders={"index": str(i + 1)},
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        )
        for i in range(4)
    ),
    SensorEntityDescription(
        key="charge_voltage_limit",
        translation_key="charge_voltage_limit",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="discharge_voltage_limit",
        translation_key="discharge_voltage_limit",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="charge_current_limit",
        translation_key="charge_current_limit",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="discharge_current_limit",
        translation_key="discharge_current_limit",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    # Disabled by default: it changes on every poll, so it would write a new state to the
    # recorder every few seconds for little day-to-day use.
    SensorEntityDescription(
        key="device_timestamp",
        translation_key="device_timestamp",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    *(
        SensorEntityDescription(
            key=f"cell_{i + 1}_voltage",
            translation_key="cell_voltage",
            translation_placeholders={"index": str(i + 1)},
            device_class=SensorDeviceClass.VOLTAGE,
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=3,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        )
        for i in range(CELL_COUNT)
    ),
    SensorEntityDescription(
        key="wifi_signal",
        translation_key="wifi_signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    *_DIAGNOSTIC_INT_SENSORS,
)

# Disabled by default: every pack in the bank reports the same values, so one of them is
# enough to enable these on. A second one can serve as a fallback.
_BANK_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="bank_pack_count",
        translation_key="bank_pack_count",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="bank_soc",
        translation_key="bank_soc",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="bank_voltage",
        translation_key="bank_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="bank_current",
        translation_key="bank_current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="bank_power",
        translation_key="bank_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_registry_enabled_default=False,
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            state_class=SensorStateClass.MEASUREMENT,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        )
        for key in ("bank_temperature_max", "bank_temperature_min")
    ),
    *(
        SensorEntityDescription(
            key=key,
            translation_key=key,
            device_class=SensorDeviceClass.CURRENT,
            native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
        )
        for key in ("bank_charge_current_limit", "bank_discharge_current_limit")
    ),
)


@dataclass(frozen=True)
class BatteryProfile:
    """A named field mapping for one Felicity Solar battery model."""

    name: str
    confidence: str  # "verified" (checked against real hardware) or "best_effort"
    type_code: int | None
    subtype_code: int | None
    sensors: tuple[SensorEntityDescription, ...] = _COMMON_SENSORS
    parse: Callable[[dict[str, Any]], dict[str, Any]] = field(default=parse_common)

    @property
    def is_generic(self) -> bool:
        """True for the catch-all fallback used when no model-specific profile matches."""
        return self.type_code is None

    def matches(self, raw: dict[str, Any]) -> bool:
        """Return True if this profile applies to the given raw response."""
        if self.type_code is None:
            return True
        return raw.get("Type") == self.type_code and raw.get("SubType") == self.subtype_code


# A 24 V, 8-cell pack. BTemp[1] only ever reported 256 to 259 and 512 and didn't follow
# ambient changes: the vendor app showed 26 °C where BTemp[1][1] == 512 scaled to 51.2 °C.
# The BtemList temperature mapping was cross-checked live against the vendor app.
FLA24100_PROFILE = BatteryProfile(
    name="FLA24100",
    confidence="verified",
    type_code=112,
    subtype_code=6100,
)

# Reported in issue #103: a 24 V/460 Ah, 8-cell pack. BTemp[1] reported [256, 258] (a bogus
# 25.8 °C max) while the vendor app showed 33 °C, matching BtemList. Voltage, current, SOC,
# limits, cell voltages and the BtemList temperature mapping were cross-checked against the
# vendor app. Its report had no BmsCnt (cycle_count), which depends on the WiFi module's
# firmware (see parse_common()).
# Known caveat (same as the FLA48460TG2-EU): BatsocList[0][2] (capacity) reads 500000
# (500.0 Ah), the BMS-reported capacity, while the vendor app and nameplate say 460 Ah.
FLA24460_EU_PROFILE = BatteryProfile(
    name="FLA24460-EU",
    confidence="verified",
    type_code=112,
    subtype_code=6500,
)

# Reported in issue #69: a 51.2 V/171 Ah, 16-cell pack. BTemp[1] reported [256, 256] (a
# bogus 25.6 °C max) while the vendor app showed 20 °C, matching BtemList. Voltage, current,
# SOC, cycle count, limits, max/min cell and the BtemList temperature mapping were
# cross-checked against the vendor app.
# Known caveat (same as the FLA48460TG2-EU): BatsocList[0][2] (capacity) reads 200000
# (200.0 Ah), the BMS-reported capacity, while the vendor app and nameplate say 171 Ah.
FLA48171_EU_PROFILE = BatteryProfile(
    name="FLA48171-EU",
    confidence="verified",
    type_code=112,
    subtype_code=7204,
)

# Reported in issue #42 as an FLA48300; the reporter later confirmed the label model is
# LUX-Y-48300LG01. The field shape/scaling was cross-checked live against the vendor app
# (including BmsCnt/cycle_count, added above) and confirmed 100% correct. Also seen: the
# FLA48280-EU (issue #132, 51.2 V/280 Ah), whose payload matched this mapping but wasn't
# cross-checked against the vendor app; its WiFi module (2.10) didn't send BmsCnt. The bank
# values were checked on a bank of four FLA48280-EU packs while discharging (issue #132).
FLA48300_PROFILE = BatteryProfile(
    name="LUX-Y-48300LG01",
    confidence="verified",
    type_code=112,
    subtype_code=7300,
    sensors=_COMMON_SENSORS + _BANK_SENSORS,
    parse=parse_with_bank,
)

# Reported in issue #50: a 48 V, 16-cell pack. The BtemList temperature mapping was
# cross-checked live against the vendor app and confirmed correct. The bank values were
# checked on two packs in parallel, while charging and discharging.
# Known caveat: BatsocList[0][2] (capacity) reads 500000 (500.0 Ah) against the 460 Ah
# nameplate: the BMS reports the capacity class of its SubType (500 Ah for 7500), not the
# nameplate rating; see parse_common().
FLA48460TG2_PROFILE = BatteryProfile(
    name="FLA48460TG2-EU (GT2)",
    confidence="verified",
    type_code=112,
    subtype_code=7500,
    sensors=_COMMON_SENSORS + _BANK_SENSORS,
    parse=parse_with_bank,
)

# The reference model. On firmware M1 203, two packs in one bank both reported BTemp
# [[240, 230], [512, 256]] (a bogus 51.2 °C max under the old BTemp mapping) while the vendor
# app showed 23 °C and 24 °C, matching each pack's own BtemList.
FLB48314TG1H_PROFILE = BatteryProfile(
    name="FLB48314TG1-H",
    confidence="verified",
    type_code=112,
    subtype_code=7353,
    sensors=_COMMON_SENSORS + _BANK_SENSORS,
    parse=parse_with_bank,
)

# Reported in issue #59 (Felicity LUX-E series): a 48 V/100 Ah, 16-cell pack. BTemp[1]
# reported [769, 256] (a bogus 76.9 °C max) while the vendor app showed 20-21 °C, matching
# BtemList. Voltage, current, SOC and the BtemList temperature mapping were cross-checked
# against the vendor app. Also seen: the FLB48100WG1-H (issue #118, 51.2 V/100 Ah,
# self-heating), whose payload was consistent with this mapping.
LUX_E_48100LG03_PROFILE = BatteryProfile(
    name="LUX-E-48100LG03",
    confidence="verified",
    type_code=112,
    subtype_code=7100,
)

# Reported in issue #73 (Felicity LUX-E series): a 48 V/250 Ah, 16-cell pack. BTemp[1] reported
# [256, 256] (a bogus 25.6 °C max) while the vendor app showed 20 °C on all four probes,
# matching BtemList. Voltage, current, SOC, capacity, limits, cell voltages, charging state
# and the BtemList temperature mapping were cross-checked against the vendor app. Its report
# had no BmsCnt (cycle_count), which depends on the WiFi module's firmware (see
# parse_common()). Also seen: the
# FLA48200-P (issue #129, 51.2 V/205 Ah), whose owner confirmed the readings against the
# vendor app.
LUX_E_48250LG03_PROFILE = BatteryProfile(
    name="LUX-E-48250LG03",
    confidence="verified",
    type_code=112,
    subtype_code=7250,
)


# Felicity Solar FLH48100UG1 high-voltage stack (five modules observed).
# Type=119, SubType=201: the payload comes from the stack's FLH48100UCG1 control module,
# which is also the model and serial the Felicity app shows (DevSN prefix 1402048100).
# Cross-checked against Felicity Shine and local observations. This is a BEST-EFFORT / PARTIAL mapping, not a full 80-cell
# bank monitor or a source for charging/discharging safety decisions.
#
# The payload layout differs from the Type=112 low-voltage profiles; see
# tests/fixtures/flh48100ug1_response.json for a real payload.
# The vendor app shows BatcelList[0] as 16 module-voltage slots, unused ones at 0.
HV_MAX_MODULES = 16
# Stack size assumed when BMSpara[0][0] is missing or out of range: the 5-module FLH48100UG1 stack.
# A 12-module LUX-X-96050HG01 (#122) also reported its own count there.
HV_DEFAULT_MODULES = 5


def _hv119_module_count(raw: dict[str, Any]) -> int:
    """Number of modules in the stack, from BMSpara[0][0].

    The vendor app labels this field "Series And Parallel Quantity"; it read 5 on a
    5-module FLH48100UG1 stack (#108) and 2 on two parallel FLB48314TG1-H packs.
    """
    count = _path(raw, "BMSpara", 0, 0)
    if type(count) is int and 1 <= count <= HV_MAX_MODULES:
        return count
    return HV_DEFAULT_MODULES


def _hv119_location(
    raw: dict[str, Any], key: str, col: int, *, max_position: int, module_count: int
) -> tuple[int, int] | None:
    """Decode packed Type 119 (SubType 101/200/201/202) module and cell/probe position.

    The high byte is the zero-based module index, the low byte is the
    zero-based cell/probe index. Codes 12 and 258 are 1/13 and 2/3.
    Confirmed against Felicity Shine on 2026-11-13: BTemp[1] codes
    1 and 769 correspond to Module 1 / Probe 2 and Module 4 / Probe 2.
    """
    code = _path(raw, key, 1, col)
    if type(code) is not int or not 0 <= code <= 65534:
        return None
    module_index, within_module_index = divmod(code, 256)
    if module_index >= module_count or within_module_index >= max_position:
        return None
    return module_index + 1, within_module_index + 1


# SubTypes sharing the Type 119 HV layout: 101 = LUX-X-96050HG01, 200 = LUX-Y-48100HG01,
# 201 = FLH48100UG1, 202 = FLH48100UG2.
_HV_119_SUBTYPES = (101, 200, 201, 202)


def parse_lux_y_48100hg01(raw: dict[str, Any]) -> dict[str, Any]:
    """Best-effort HV local bank extrema and one partial 16-cell sample.

    Each module has 16 cells, but BatcelList[1] in the observed local
    response exposes only 16 individual values, not every cell in the stack.
    """
    if raw.get("Type") != 119 or raw.get("SubType") not in _HV_119_SUBTYPES:
        raise ValueError("HV profile requires Type=119, SubType 101, 200, 201 or 202")
    data = parse_common(raw)
    module_count = _hv119_module_count(raw)

    maximum = _scaled(raw, "BTemp", 0, 0, 10)
    minimum = _scaled(raw, "BTemp", 0, 1, 10)
    data["temperature_max"] = maximum
    data["temperature_min"] = minimum
    # BtemList contains unrelated fields for the HV model.
    for i in range(4):
        data[f"temperature_{i + 1}"] = None

    for label, col in (("max", 0), ("min", 1)):
        location = (
            _hv119_location(raw, "BTemp", col, max_position=4, module_count=module_count)
            if (maximum if label == "max" else minimum) is not None
            else None
        )
        data[f"temperature_{label}_module"] = location[0] if location else None
        data[f"temperature_{label}_probe"] = location[1] if location else None

    # BatcelList[0] holds one voltage per module (confirmed on a 5-module stack); slots past
    # the module count read 0, so they're reported as missing rather than 0 V.
    # Do not infer cell-by-cell telemetry for modules 2..N from this row.
    for i in range(HV_MAX_MODULES):
        voltage = _scaled(raw, "BatcelList", 0, i, 100) if i < module_count else None
        data[f"hv_module_{i + 1}_voltage"] = voltage

    for i in range(CELL_COUNT):
        value = _scaled(raw, "BatcelList", 1, i, 1000)
        data[f"cell_{i + 1}_voltage"] = value

    maximum_cell = _scaled(raw, "BMaxMin", 0, 0, 1000)
    minimum_cell = _scaled(raw, "BMaxMin", 0, 1, 1000)
    data["max_cell_voltage"] = maximum_cell
    data["min_cell_voltage"] = minimum_cell
    for label, col in (("max", 0), ("min", 1)):
        location = (
            _hv119_location(raw, "BMaxMin", col, max_position=16, module_count=module_count)
            if (maximum_cell if label == "max" else minimum_cell) is not None
            else None
        )
        data[f"{label}_cell_module"] = location[0] if location else None
        data[f"{label}_cell_index"] = location[1] if location else None
        # The legacy cell-number sensor expects the same absolute bank-wide
        # ordinal for every model; flatten the module-major Nx16 positions.
        data[f"{label}_cell_number"] = (location[0] - 1) * 16 + location[1] if location else None

    # The reported 100 A in BLVolCu is not a verified continuous safe limit.
    data["charge_current_limit"] = None
    data["discharge_current_limit"] = None
    return data


_HV_119_201_MODULE_SENSORS: tuple[SensorEntityDescription, ...] = tuple(
    SensorEntityDescription(
        key=f"hv_module_{i}_voltage",
        translation_key="hv_module_voltage",
        translation_placeholders={"index": str(i)},
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    for i in range(1, HV_MAX_MODULES + 1)
)

_HV_119_201_POSITION_SENSORS: tuple[SensorEntityDescription, ...] = tuple(
    SensorEntityDescription(
        key=f"{prefix}_{suffix}",
        translation_key=f"{prefix}_{suffix}",
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    for prefix, suffixes in (
        ("max_cell", ("module", "index")),
        ("min_cell", ("module", "index")),
        ("temperature_max", ("module", "probe")),
        ("temperature_min", ("module", "probe")),
    )
    for suffix in suffixes
)

# Preserve the stable cell_N_voltage entity keys while making clear that they
# describe module 1's 16 cells, not every cell across the entire HV stack.
_HV_119_201_CELL_SENSORS: tuple[SensorEntityDescription, ...] = tuple(
    replace(
        desc,
        translation_key="module_1_cell_voltage",
    )
    if desc.key.startswith("cell_") and desc.key.endswith("_voltage")
    else desc
    for desc in _COMMON_SENSORS
    if desc.key
    not in {
        "charge_current_limit",
        "discharge_current_limit",
        *(f"temperature_{i}" for i in range(1, 5)),
    }
)


# Named LUX-Y-48100HG01 until #167 showed that this is the SubType 200 stack's product name;
# Felicity sells the FLH48100UCG1-controlled stack as the FLH48100UG1.
FLH48100UG1_PROFILE = BatteryProfile(
    name="FLH48100UG1",
    confidence="best_effort",
    type_code=119,
    subtype_code=201,
    sensors=_HV_119_201_CELL_SENSORS + _HV_119_201_POSITION_SENSORS + _HV_119_201_MODULE_SENSORS,
    parse=parse_lux_y_48100hg01,
)

# Reported in issue #167: a LUX-Y-48100HG01 HV stack (Type=119, SubType=200) behind its
# LUX-Y-48100HCG01 control module (DevSN prefix 1000110034), with the same payload layout as
# the FLH48100UG1, so it reuses that parser and sensors. The BMS reports 12 modules of 16 cells
# (BMSpara[0][0] = 12, 12 non-zero BatcelList[0] slots at ~53.4 V each) for a 641 V/100 Ah,
# 61.44 kWh stack. Voltage, current, SOC, capacity, BTemp extrema and positions, max/min cell
# and positions, module voltages and voltage limits were cross-checked against the vendor app.
# Its 100 A current limits also matched the app, but stay suppressed like the other HV stacks'.
LUX_Y_48100HG01_PROFILE = BatteryProfile(
    name="LUX-Y-48100HG01",
    confidence="verified",
    type_code=119,
    subtype_code=200,
    sensors=FLH48100UG1_PROFILE.sensors,
    parse=parse_lux_y_48100hg01,
)

# Reported in issue #122: a LUX-X-96050HG01 HV stack (Type=119, SubType=101) behind its
# LUX-X-96050HCG01 controller, with the same payload layout as the FLH48100UG1, so it
# reuses that parser and sensors. The BMS reports 12 modules of 16 cells (BMSpara[0][0] = 12,
# 12 non-zero BatcelList[0] slots at ~52.4 V each) for a 614.4 V/50 Ah, 30.72 kWh stack.
# Voltage, current (negative while discharging), SOC, capacity (50 Ah), BTemp extrema and
# positions, max/min cell and positions, module voltages and voltage limits were
# cross-checked against the vendor app. Its 50 A current limits also matched the app, but
# stay suppressed like the FLH48100UG1's until that parser handles them per model.
LUX_X_96050HG01_PROFILE = BatteryProfile(
    name="LUX-X-96050HG01",
    confidence="verified",
    type_code=119,
    subtype_code=101,
    sensors=FLH48100UG1_PROFILE.sensors,
    parse=parse_lux_y_48100hg01,
)

# Reported in issue #168: an FLH48100UG2 HV stack (Type=119, SubType=202) behind its
# FLH48100UCG2 control module (DevSN prefix 1403048100), with the same payload layout as the
# FLH48100UG1, so it reuses that parser and sensors. The BMS reports 6 modules of 16 cells
# (BMSpara[0][0] = 6, 6 non-zero BatcelList[0] slots at ~54 V each) for a 307.2 V/100 Ah,
# 30.72 kWh stack. Voltage, current, capacity, BTemp extrema and positions, min cell and position,
# module voltages and voltage limits were cross-checked against the vendor app. Its SOC (1 %
# lower) and max-cell position (module 6 cell 13 vs cell 9) lagged the payload, as the app
# aggregates them with a delay. Its 100 A current limits matched the app but stay suppressed.
FLH48100UG2_PROFILE = BatteryProfile(
    name="FLH48100UG2",
    confidence="verified",
    type_code=119,
    subtype_code=202,
    sensors=FLH48100UG1_PROFILE.sensors,
    parse=parse_lux_y_48100hg01,
)


# Fallback for any Felicity battery reporting a Type/SubType we haven't verified yet.
# Same field shape/scaling as the verified profile (the protocol is believed to be shared
# across the Felicity WiFi-battery family) but not confirmed against real hardware - treat
# these values as best-effort and always check the raw_data diagnostic sensor.
DEFAULT_PROFILE = BatteryProfile(
    name="Generic Felicity Solar Battery",
    confidence="best_effort",
    type_code=None,
    subtype_code=None,
)

PROFILES: tuple[BatteryProfile, ...] = (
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
)


# Keys only Felicity *inverters* send on the same port (issue #64: a Type=81 three-phase
# hybrid inverter), versus the per-pack keys every supported battery sends.
_INVERTER_KEYS = ("ACin", "ACout", "PV", "pFlow", "busVp")
_BATTERY_PACK_KEYS = ("BattList", "BatsocList")


def is_inverter_payload(raw: dict[str, Any]) -> bool:
    """True if the response comes from a Felicity inverter rather than a battery.

    Inverters answer the same local query with AC/PV/bus fields and no per-pack battery
    fields, so every battery sensor would parse as None - no battery profile can fix that.
    """
    if any(key in raw for key in _BATTERY_PACK_KEYS):
        return False
    return any(key in raw for key in _INVERTER_KEYS)


def select_profile(raw: dict[str, Any]) -> BatteryProfile:
    """Pick the best matching profile for a raw device response."""
    for profile in PROFILES:
        if profile.matches(raw):
            return profile
    return DEFAULT_PROFILE
