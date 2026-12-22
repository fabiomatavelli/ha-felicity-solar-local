# 🔋 Felicity Solar Local for Home Assistant

[![Home Assistant Marketplace / HACS](https://img.shields.io/badge/Home%20Assistant-Marketplace%20%2F%20HACS-%2303a9f4.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=fabiomatavelli&repository=ha-felicity-solar-local&category=integration)
[![Tests](https://github.com/fabiomatavelli/ha-felicity-solar-local/actions/workflows/test.yml/badge.svg)](https://github.com/fabiomatavelli/ha-felicity-solar-local/actions/workflows/test.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/fabiomatavelli/ha-felicity-solar-local/python-coverage-comment-action-data/endpoint.json)](https://github.com/fabiomatavelli/ha-felicity-solar-local/tree/python-coverage-comment-action-data)

A Home Assistant custom integration that reads Felicity Solar battery data **directly over
your local network** - no cloud account, no internet dependency. It talks to the battery's
onboard WiFi module using its local TCP/JSON protocol.

> Looking for the cloud-based integration instead (Shine/FSolar account, inverters + batteries)?
> See [`felicity_solar_hacs`](https://github.com/matheustavarestrindade/felicity_solar_hacs).

## ✨ Features

- **Local polling, no cloud**: connects straight to the battery's IP over TCP.
- **UI configuration**: add a battery by IP, no YAML required.
- **Exact model and nameplate rating**: the device shows the battery's exact model, and rated capacity (Ah) and rated energy (kWh) sensors, looked up from the serial number in Felicity's product catalog.
- **All battery data**: voltage, current, power, SOC, SOH, capacity, cycle count (only when the battery's WiFi module firmware reports it), all 16
  individual cell voltages, min/max cell voltage, temperatures, charge/discharge limits,
  heater status (on self-heating models such as the FLB48314TG1-H), fault/warning codes.
- **Wi-Fi signal**: the battery's signal strength in dBm, to help explain dropouts (disabled by default).
- **Problem sensor**: turns on when the battery or its BMS reports a fault code, ready to use in a notification automation.
- **Bank values**: on the LUX-Y-48300LG01, FLA48280-EU and [other 280/300 Ah models](docs/supported-models.md#type-112--subtype-7300), FLA48460TG2-EU, FLB48314TG1 and FLB48314TG1-H, packs connected in parallel also report
  the whole bank's SOC, voltage, current, power, temperature range and current limits (disabled
  by default - see [Bank values](docs/verified-profiles.md#bank-values)).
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

Home Assistant also discovers batteries on its own through DHCP: their WiFi modules request an address with a `FLS_BL602-xxxxxx` or `Bouffalolab_BL602-xxxxxx` hostname, and each one that answers as a battery shows up under **Settings** > **Devices & Services** > **Discovered**, ready to add with one click. Discovery also keeps a configured battery's IP address up to date when its DHCP lease changes, and adds its MAC address to the device page. It only works when Home Assistant sees the battery's DHCP traffic (same network/VLAN) or a router integration reports it as a device tracker; otherwise add the battery by IP as above.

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

**Looking for your model? See the [full list of supported models](docs/supported-models.md).** The integration reads a battery by the `Type`/`SubType` codes it reports, which many models share, so it covers many more models than the ones below.

These are the models whose readings were compared with Felicity's app or cloud:

| Model | Pack | Type / SubType | Status | Notes |
|---|---|---|---|---|
| FLA24100 | 24 V/100 Ah | 112 / 6100 | ✅ Verified | [Details](docs/verified-profiles.md#fla24100) |
| FLA24460-EU | 24 V/460 Ah | 112 / 6500 | ✅ Verified | [Details](docs/verified-profiles.md#fla24460-eu) |
| FLA48171-EU | 51.2 V/171 Ah | 112 / 7204 | ✅ Verified | [Details](docs/verified-profiles.md#fla48171-eu) |
| FLA48200-P | 51.2 V/205 Ah | 112 / 7250 | ✅ Verified | [Details](docs/verified-profiles.md#lux-e-48250lg03) |
| FLA48460TG2-EU (GT2) | 48 V/460 Ah | 112 / 7500 | ✅ Verified | [Details](docs/verified-profiles.md#fla48460tg2-eu-gt2) |
| FLB48314TG1-H | 51.2 V/314 Ah | 112 / 7353 | ✅ Verified | [Details](docs/verified-profiles.md#flb48314tg1-h) |
| FLH48100UG1 (FLH48100UCG1) | High-voltage stack | 119 / 201 | ⚠️ Partial | [Details](docs/verified-profiles.md#flh48100ug1) |
| FLH48100UG2 (FLH48100UCG2) | High-voltage stack | 119 / 202 | ✅ Verified | [Details](docs/verified-profiles.md#flh48100ug2) |
| LUX-E-48100LG03 | 48 V/100 Ah | 112 / 7100 | ✅ Verified | [Details](docs/verified-profiles.md#lux-e-48100lg03) |
| LUX-E-48250LG03 | 48 V/250 Ah | 112 / 7250 | ✅ Verified | [Details](docs/verified-profiles.md#lux-e-48250lg03) |
| LUX-X-96050HG01 (LUX-X-96050HCG01) | High-voltage stack | 119 / 101 | ✅ Verified | [Details](docs/verified-profiles.md#lux-x-96050hg01) |
| LUX-Y-48100HG01 (LUX-Y-48100HCG01) | High-voltage stack | 119 / 200 | ✅ Verified | [Details](docs/verified-profiles.md#lux-y-48100hg01) |
| LUX-Y-48300LG01 (FLA48300) | 48 V/300 Ah | 112 / 7300 | ✅ Verified | [Details](docs/verified-profiles.md#lux-y-48300lg01) |
| Felicity inverters (e.g. Type 81 three-phase hybrid) | — | — | ❌ Not supported | See below |
| Other Felicity WiFi batteries | — | — | 🟢 Expected to work or ⚪ untested | [Full list](docs/supported-models.md) |

**Batteries without a profile** still load, on a best-effort generic profile with the same field names. They likely speak the same protocol, but their scaling is **not verified**; enable the raw data sensor (see Configuration above) to see the untouched payload.

**Inverters** answer on the same port, but with a different payload - see [#64](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/64). Setup is refused and existing entries get a repair pointing to [partach/ha_felicity](https://github.com/partach/ha_felicity), a community integration focused on Felicity inverters. Felicity batteries with their own WiFi module can still be added here, each by its own IP address (for several identical packs, one battery's diagnostics are enough for a profile request).

**The "Capacity reported by BMS" sensor** (`capacity`) can read higher than the battery's nameplate (e.g. 350 Ah on the 314 Ah FLB48314TG1-H), because it shows what the BMS reports. The nameplate is in the `rated_capacity` sensor. [Verified profiles](docs/verified-profiles.md#notes-for-every-model) explains this, where temperatures come from and why some batteries have no cycle count.

**Have a different Felicity Solar WiFi battery?** You don't need to write any code, or install anything beyond this integration:

1. Set it up as usual - unrecognized models still load, on a generic best-effort profile, and Home Assistant shows a repair under **Settings** > **System** > **Repairs** saying the model isn't recognized, with a **Learn more** link that opens a new GitHub issue for it.
2. Download the battery's diagnostics (**Settings** > **Devices & services** > **Felicity Solar Local** > the ⋮ menu of the battery's entry > **Download diagnostics**) - the serial numbers, IP address and MAC address are already redacted, except for the serial's first 10 digits, the model's product code - and attach the file to that issue, along with the exact model from the battery's label and, if you have the Felicity app, a few of its readings (SOC, voltage, current, temperatures) to cross-check against.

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
(`timeZMin`, in minutes - both test batteries reported `60`, i.e. UTC+1) and WiFi signal
(`rssi`, in dBm) alongside its own copy of the current time. The main query's own `date` field
carries no timezone, so the offset is what correctly timezone-localizes the **Device timestamp**
sensor, and the signal feeds the **Wi-Fi signal** sensor. It's queried every 5 minutes, not every
poll. It's sent over the same connection as the main query when persistent, never a second
concurrent one - the device's embedded TCP stack may only tolerate one client at a time.
The **Device timestamp** sensor is disabled by default, since its value changes on every poll and would write a new state to the recorder every few seconds; enable it from the entity's settings if you need it.

## 👨‍💻 Author

Created and maintained by **Fábio Matavelli** ([@fabiomatavelli](https://github.com/fabiomatavelli)).

Contributions welcome - see [CONTRIBUTING.md](CONTRIBUTING.md).
