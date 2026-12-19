# 🔋 Felicity Solar Local for Home Assistant

[![Home Assistant Marketplace / HACS](https://img.shields.io/badge/Home%20Assistant-Marketplace%20%2F%20HACS-%2303a9f4.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=fabiomatavelli&repository=ha-felicity-solar-local&category=integration)
[![Tests](https://github.com/fabiomatavelli/ha-felicity-solar-local/actions/workflows/test.yml/badge.svg)](https://github.com/fabiomatavelli/ha-felicity-solar-local/actions/workflows/test.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/fabiomatavelli/ha-felicity-solar-local/python-coverage-comment-action-data/endpoint.json)](https://github.com/fabiomatavelli/ha-felicity-solar-local/tree/python-coverage-comment-action-data)

A Home Assistant custom integration that reads Felicity Solar battery data **directly over
your local network** - no cloud account, no internet dependency. It talks to the battery's
onboard WiFi module using its local TCP/JSON protocol.

Felicity's LUX-E and LUX-Y series (e.g. LUX-E-48100LG03, LUX-Y-48300LG01) are supported too (see [Battery model support](#-battery-model-support)).

> Looking for the cloud-based integration instead (Shine/FSolar account, inverters + batteries)?
> See [`felicity_solar_hacs`](https://github.com/matheustavarestrindade/felicity_solar_hacs).

## ✨ Features

- **Local polling, no cloud**: connects straight to the battery's IP over TCP.
- **UI configuration**: add a battery by IP, no YAML required.
- **Exact model and nameplate rating**: the device shows the battery's exact model, and rated capacity (Ah) and rated energy (kWh) sensors, looked up from the serial number in Felicity's product catalog.
- **All battery data**: voltage, current, power, SOC, SOH, capacity, cycle count (only when the battery's WiFi module firmware reports it), all 16
  individual cell voltages, min/max cell voltage, temperatures, charge/discharge limits,
  heater status (on self-heating models such as the FLB48314TG1-H), fault/warning codes.
- **Nothing hidden**: an optional diagnostic "Raw data" sensor exposes the complete device
  payload as attributes, even fields not mapped to a dedicated sensor (off by default - see
  Configuration below).
- **Translated**: English, Portuguese (Brazil and Portugal), Spanish, German, French, Italian, Ukrainian and Russian. Spotted an awkward translation? PRs from native speakers are very welcome.
- **Multi-model aware**: sensor field mapping is looked up per battery model (see
  [Battery model support](#-battery-model-support) below) instead of hardcoded to one model.

## 🛠️ Installation

Requires **Home Assistant 2026.3.0 or newer**.

### Method 1: Marketplace / HACS (Recommended)

This integration is in the default catalog, so no custom repository is needed. On Home
Assistant 2026.11 and newer, the community catalog is the built-in **Marketplace**
(**Settings** > **Marketplace**); on 2026.3-2026.10 it's **HACS**. Both install from the same
catalog.

[![Open your Home Assistant instance and open this repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=fabiomatavelli&repository=ha-felicity-solar-local&category=integration)

**One-click:** click the badge above (requires [My Home Assistant](https://www.home-assistant.io/integrations/my/) set up on your instance) and select **Download** in the dialog that opens.

**Manual steps:**

1. In Home Assistant, open the **Marketplace** (**Settings** > **Marketplace**), or **HACS** on older versions.
2. Search for **Felicity Solar Local** and select it.
3. Select **Download** and confirm.
4. **Restart Home Assistant**.

### Method 2: Manual

1. Download the latest release from this repository.
2. Copy the `custom_components/felicity_solar_local` folder into your Home Assistant
   `/config/custom_components/` directory.
3. **Restart Home Assistant**.

## ⚙️ Configuration

1. Find your battery's local IP address (check your router's DHCP leases).
2. In Home Assistant, go to **Settings** > **Devices & Services** > **+ Add Integration**.
3. Search for **Felicity Solar Local**.
4. Enter the battery's IP address (port defaults to `53970`).
5. Repeat for each additional battery - one config entry per battery/IP.

Home Assistant also discovers batteries on its own through DHCP: their WiFi modules request an address with a `FLS_BL602-xxxxxx` hostname, and each one that answers as a battery shows up under **Settings** > **Devices & Services** > **Discovered**, ready to add with one click. Discovery also keeps a configured battery's IP address up to date when its DHCP lease changes. It only works when Home Assistant sees the battery's DHCP traffic (same network/VLAN) or a router integration reports it as a device tracker; otherwise add the battery by IP as above.

Update interval (default 5s) and the **Keep connection open** toggle (on by default) can be
changed afterwards from the integration's **Configure** button. The battery's TCP server
tolerates multiple queries on the same open connection, so by default the integration keeps
it open between polls instead of reconnecting every time - with automatic reconnect if it
ever drops, and OS-level TCP keepalive so a dropped connection is noticed between polls
rather than only on the next failed query. Disabling **Keep connection open** switches to
reconnecting on every poll and raises the minimum interval to 10s.

If you installed this integration before persistent connections became the default, your
existing config entry will pick up the new 5s/persistent defaults automatically the next
time it reloads (e.g. on a Home Assistant restart), unless you've already set the update
interval/**Keep connection open** explicitly via **Configure**.

The same **Configure** dialog also has an **Enable raw data sensor** toggle (off by default).
Its `extra_state_attributes` embed the entire raw device payload, and re-writing that on every
poll adds meaningful recorder/frontend overhead at the fast default interval - turn it on for
troubleshooting or when capturing data to contribute a new battery model profile, and back off
otherwise.

**Invert current/power sign** (on by default) is also in that dialog, and it changes what the
current and power sensors report. Home Assistant's convention for batteries is negative while
charging and positive while discharging; these batteries report the opposite. The integration
flips the sign by default so the sensors match the convention out of the box - which is what
makes them usable directly in the Energy dashboard and in `state_class: measurement` templates
without a helper. Turn it off to pass through the battery's raw sign unmodified. Only the
`current` and `power` sensors are affected - the raw data sensor and the `raw_data` section of a
diagnostics download always show the device's own unmodified values, whatever this is set to.

### Confirming your battery works before setting up the integration

Run the standalone probe script against your battery's IP to confirm it speaks the protocol
and see its raw data:

```console
python3 scripts/probe.py <battery-ip>
```

This prints the payload untouched, serial numbers (`DevSN`/`wifiSN`) included - for
anything you'll post publicly, use `--report` instead (see below), which redacts them.

### Removing the integration

This integration follows standard Home Assistant removal - no extra steps are needed:

1. Go to **Settings** > **Devices & services** and select **Felicity Solar Local**.
2. For each battery entry, select the ⋮ menu and choose **Delete**.

This removes the config entry and all of its devices and entities. If you installed the
integration from the Marketplace (HACS) and want to remove its files as well, uninstall it
from there afterwards and restart Home Assistant.

## 🔋 Battery model support

| Model | Type / SubType | Status | Notes |
|---|---|---|---|
| Felicity Solar FLA24100 | 112 / 6100 | ✅ Verified | 24 V/100 Ah, 8-cell pack. Temperatures were cross-checked live against the vendor app; See `profiles.py`. |
| Felicity Solar FLA24460-EU | 112 / 6500 | ✅ Verified | Reported in [#103](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/103); 24 V/460 Ah, 8-cell pack. Voltage, current, SOC, limits, cell voltages and temperatures cross-checked against the vendor app. Cycle count wasn't in its report (see the note on cycle count below). Known caveat: the `capacity` sensor reads 500 Ah, the capacity its BMS reports, while the vendor app and nameplate say 460 Ah (see the note on capacity below). |
| Felicity Solar FLA48171-EU | 112 / 7204 | ✅ Verified | Reported in [#69](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/69); 51.2 V/171 Ah, 16-cell pack. Voltage, current, SOC, cycle count, limits, max/min cell and temperatures cross-checked against the vendor app. Known caveat: the `capacity` sensor reads 200 Ah, the capacity its BMS reports, while the vendor app and nameplate say 171 Ah (see the note on capacity below). |
| Felicity Solar FLA48460TG2-EU (GT2) | 112 / 7500 | ✅ Verified | Reported in [#50](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/50); 48 V/460 Ah, 16-cell pack. Temperatures cross-checked live against the vendor app. Known caveat: the `capacity` sensor reads 500 Ah, the capacity its BMS reports, while the nameplate says 460 Ah (see the note on capacity below). |
| Felicity Solar FLB48314TG1-H | 112 / 7353 | ✅ Verified | 51.2 V/314 Ah, 16-cell pack. Field scaling cross-checked live against the same battery's cloud API readings. Temperatures cross-checked live against the vendor app on two packs. Cycle count (sent since its WiFi module went to firmware 2.19) cross-checked against the vendor app. See `profiles.py`. Known caveat: the `capacity` sensor reads 350 Ah, the capacity its BMS reports, while the vendor app and nameplate say 314 Ah (see the note on capacity below). |
| Felicity Solar LUX-E-48100LG03 | 112 / 7100 | ✅ Verified | Reported in [#59](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/59); 48 V/100 Ah, 16-cell pack. Voltage, current, SOC and temperatures cross-checked against the vendor app. Also seen: the FLB48100WG1-H (51.2 V/100 Ah, 16-cell pack, [#118](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/118)); its payload matched the mapping, but it hasn't been cross-checked against the vendor app. |
| Felicity Solar LUX-E-48250LG03 | 112 / 7250 | ✅ Verified | Reported in [#73](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/73); 48 V/250 Ah, 16-cell pack. Voltage, current, SOC, capacity, limits, cell voltages and temperatures cross-checked against the vendor app. Cycle count wasn't in its report (see the note on cycle count below). Also seen: the FLA48200-P (51.2 V/205 Ah, 16-cell pack, [#129](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/129)); its owner confirmed voltage, current, SOC, cell voltages, temperatures and limits against the vendor app. Its `capacity` sensor reads 250 Ah, the SubType's capacity class, while `rated_capacity` shows the 205 Ah nameplate (see the note on capacity below). |
| Felicity Solar LUX-X-96050HG01 (LUX-X-96050HCG01) | 119 / 101 | ✅ Verified | Reported in [#122](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/122); the battery identifies as its LUX-X-96050HCG01 controller. High-voltage stack with the same payload layout as the LUX-Y-48100HG01 below, so it shares its sensors and caveats (**not** a complete cell readout: the 16 cell voltages are Module 1's only, individual temperature probes are hidden, current limits are suppressed). Tested as a 614.4 V/50 Ah (30.72 kWh) stack that the BMS reports as 12 modules of 16 cells. Voltage, current (negative while discharging), SOC, capacity, bank temperature and cell-voltage extrema with their module/probe or cell positions, module voltages and voltage limits cross-checked against the vendor app. |
| Felicity Solar LUX-Y-48100HG01 (FLH48100UCG1) | 119 / 201 | ⚠️ Partial / field-verified | Reported in [#108](https://github.com/fabiomatavelli/ha-felicity-solar-local/pull/108); the battery identifies as its FLH48100UCG1 control module (that's the model and serial the Felicity app shows). 51.2 V/100 Ah, 16-cell high-voltage modules, tested as a 5-module (80-cell) stack: bank voltage, SOC/SOH, bank cell-voltage and temperature extrema, their packed module/cell or probe locations (temperature probe positions cross-checked with Felicity Shine on 2026-11-13), one voltage per module, and the 16 Module 1 cell voltages exposed by local WiFi (confirmed via bank-wide extrema in multiple samples). **Not** a complete 80-cell readout. The module count comes from the payload (`BMSpara[0][0]`, shown in the app as "Series And Parallel Quantity"), with up to 16 module voltage sensors created only for the modules present; only a 5-module stack has been tested, so other sizes are best-effort (see [#113](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/113)). Individual temperature probes are hidden; reported 100 A current limit fields are suppressed because their operational semantics are unverified. |
| Felicity Solar LUX-Y-48300LG01 (FLA48300) | 112 / 7300 | ✅ Verified | Reported in [#42](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/42); 48 V/300 Ah, 16-cell pack. Field scaling (including cycle count) was cross-checked live against the vendor app. Also seen: the FLA48280-EU (51.2 V/280 Ah, 16-cell pack, [#132](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/132)); its payload matched the mapping, but it hasn't been cross-checked against the vendor app, and its WiFi module (firmware 2.10) didn't send the cycle count (see the note on cycle count below). Its `capacity` sensor reads 300 Ah, while `rated_capacity` shows the 280 Ah nameplate (see the note on capacity below). |
| Felicity inverters (e.g. Type 81 three-phase hybrid) | — | ❌ Not supported | This integration only reads batteries. Inverters answer on the same port, but with a different payload - see [#64](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/64). Setup is refused and existing entries get a repair pointing to [partach/ha_felicity](https://github.com/partach/ha_felicity), a community integration focused on Felicity inverters. Felicity batteries with their own WiFi module can still be added here, each by its own IP address (for several identical packs, one battery's diagnostics are enough for a profile request). |
| Other Felicity WiFi batteries | — | ⚠️ Untested (best-effort) | Same protocol assumed, falls back to a generic profile with unverified scaling. [Request a profile](#-battery-model-support) (just attach the diagnostics download) or [contribute one](CONTRIBUTING.md#adding-a-new-battery-model-profile) for your model. |

This integration was built and verified against a **Felicity Solar FLB48314TG1-H**
(`Type=112, SubType=7353`). Field names/scaling were cross-checked live against the same
battery's readings from Felicity's cloud API - see `custom_components/felicity_solar_local/profiles.py`
for the full mapping.

Temperatures, on every model, come from the pack's own probes (`BtemList`), which matched the vendor app on every model cross-checked so far. The payload's `BTemp` field is a bank-level aggregate instead: `BTemp[0]` is the max/min across all packs in the bank and `BTemp[1]` isn't a temperature at all (it reads as a bogus 25.6 to 76.9 °C), so it isn't used.

Each row above is a profile: how one `Type`/`SubType` payload is read. One SubType covers several models (SubType 7300 alone has more than a dozen, rated 279 to 300 Ah), so the device's model comes from the serial number instead: its first digits are the model's product code in Felicity's product catalog, which also gives the nameplate rating. The integration ships a copy of the catalog's battery models ([`models.json`](custom_components/felicity_solar_local/models.json)); a weekly workflow regenerates it with `scripts/update_models.py` from Felicity's public API and opens a pull request when it changes. Product codes Felicity drops from its catalog are kept, since batteries already sold keep their serial. If a serial isn't in the catalog, the device shows the profile's name and the rated capacity and rated energy sensors aren't created.

The `capacity` sensor shows the capacity the battery's BMS reports (`BatsocList[0][2]`), which isn't always the nameplate rating. It matches the capacity class the `SubType` seems to encode (e.g. 7353 → 350 Ah, 7500 → 500 Ah, 7204 → 200 Ah), which can be larger than the model's nameplate: e.g. the FLB48314TG1-H (314 Ah, reports 350 Ah), the FLA48460TG2-EU (460 Ah, reports 500 Ah) and the FLA48171-EU (171 Ah, reports 200 Ah). Read it as the BMS's capacity class; the nameplate rating is in the `rated_capacity` (Ah) and `rated_energy` (kWh) sensors, which come from the catalog. On high-voltage stacks (Type 119), the catalog names the control module rather than the stack, so they keep the profile's name and have no rated sensors.

The cycle count (`BmsCnt`) depends on the firmware of the battery's WiFi module, not its BMS. The same FLB48314TG1-H packs (BMS firmware M1 203) didn't send it on WiFi firmware 2.10, and do since Felicity updated their WiFi modules to 2.19 in December 2026; a pack on WiFi 2.15 didn't send it either ([#58](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/58)). Felicity updates the WiFi module over its cloud, and the device page shows the current versions (e.g. `M1 203, M2 8, WiFi 2.19`). Without it the `cycle_count` sensor isn't created; it appears on the next reload once the battery starts sending it.

Other Felicity WiFi-battery models likely speak the same protocol (same command, port, and
JSON shape), but scaling/field meaning for models other than the ones in the table above is
**not verified**. Unrecognized models fall back to a best-effort generic profile with the
same field names; enable the raw data sensor (see Configuration above) to see the untouched
payload regardless of profile.

**Have a different Felicity Solar WiFi battery?** You don't need to write any code, or install anything beyond this integration:

1. Set it up as usual - unrecognized models still load, on a generic best-effort profile, and Home Assistant shows a repair under **Settings** > **System** > **Repairs** saying the model isn't recognized, with a **Learn more** link that opens a new GitHub issue for it.
2. Download the battery's diagnostics (**Settings** > **Devices & services** > **Felicity Solar Local** > the ⋮ menu of the battery's entry > **Download diagnostics**) - the serial numbers and IP address are already redacted, except for the serial's first 10 digits, the model's product code - and attach the file to that issue, along with the exact model from the battery's label and, if you have the Felicity app, a few of its readings (SOC, voltage, current, temperatures) to cross-check against.

Haven't installed the integration? `python3 scripts/probe.py --report <battery-ip>` (Python 3, standard library only) prints a complete, redacted issue body and a link to paste it into. There's also a [battery profile request form](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/new?template=battery_profile.yml) if you'd rather fill in fields by hand. If you use an AI coding agent (Claude Code, Cursor, Codex, ...), you can ask it to run the `request-battery-profile` skill from a clone of this repository ([`.agents/skills/request-battery-profile`](.agents/skills/request-battery-profile/SKILL.md)) - it takes either source, checks your model isn't already supported, and opens the issue once you confirm.

Prefer to add it yourself? Compare the payload to `tests/fixtures/sample_response.json` and open a PR adding a new `BatteryProfile` to `profiles.py` (see [CONTRIBUTING.md](CONTRIBUTING.md)) - matched by your device's own `Type`/`SubType` codes so it doesn't affect other models.

## 📡 Protocol

Reverse-engineered from [`mxbode/Felicitysolar-FLA48300-WiFi-Readout`](https://github.com/mxbode/Felicitysolar-FLA48300-WiFi-Readout)
(credit to that project for documenting the command/port). That repository has no license and
is written in JavaScript; this integration is a fresh Python implementation based on the
observed protocol facts, not a port of its code. In short: plain TCP on port `53970`, send
`wifilocalMonitor:get dev real infor`, read the JSON reply up to its first `}`, then write a
single `.` byte back as an acknowledgement. The device tolerates repeated queries on the same
open connection, so with **Keep connection open** enabled (the default) the client reuses one
connection across polls, with OS-level TCP keepalive so a dropped connection is still noticed
between polls, transparently reconnecting if it goes stale, instead of reconnecting every time.

There's a second command, `wifilocalMonitor:get Date`, which returns the device's UTC offset
(`timeZMin`, in minutes - both test batteries reported `60`, i.e. UTC+1) alongside its own
copy of the current time. The main query's own `date` field carries no timezone, so this
command is queried once per coordinator lifetime (not every poll, since the offset only
changes across DST transitions) to correctly timezone-localize the **Device timestamp**
sensor. It's sent over the same connection as the main query when persistent, never a second
concurrent one - the device's embedded TCP stack may only tolerate one client at a time.
The **Device timestamp** sensor is disabled by default, since its value changes on every poll and would write a new state to the recorder every few seconds; enable it from the entity's settings if you need it.

## 👨‍💻 Author

Created and maintained by **Fábio Matavelli** ([@fabiomatavelli](https://github.com/fabiomatavelli)).

Contributions welcome - see [CONTRIBUTING.md](CONTRIBUTING.md).
