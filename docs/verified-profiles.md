# Verified profiles

What was checked for each battery profile, against which battery, and its known caveats. For the full list of models each profile covers, see [Supported battery models](supported-models.md).

## How profiles and models relate

A profile is how one `Type`/`SubType` payload is read. The field names and scaling are in [`profiles.py`](../custom_components/felicity_solar_local/profiles.py).

One SubType covers several models (SubType 7300 alone has more than a dozen, rated 279 to 300 Ah), so the device's model comes from the serial number instead: its first digits are the model's product code in Felicity's product catalog, which also gives the nameplate rating. If a serial isn't in the catalog, the device shows the profile's name and the rated capacity and rated energy sensors aren't created.

The integration ships a copy of the catalog's battery models ([`models.json`](../custom_components/felicity_solar_local/models.json)). A weekly workflow regenerates it with `scripts/update_models.py` from Felicity's public API, updates the [supported models list](supported-models.md) with `scripts/render_models_doc.py`, and opens a pull request when something changes. Product codes Felicity drops from its catalog are kept, since batteries already sold keep their serial.

## Notes for every model

### Temperatures

Temperatures, on every model, come from the pack's own probes (`BtemList`), which matched the vendor app on every model cross-checked so far. The payload's `BTemp` field is a bank-level aggregate instead: `BTemp[0]` is the max/min across all packs in the bank and `BTemp[1]` isn't a temperature at all (it reads as a bogus 25.6 to 76.9 °C), so no pack temperature uses it (see [Bank values](#bank-values) for `BTemp[0]`).

### Bank values

Packs connected in parallel each report the whole bank as well as themselves: `Batt` (voltage, current), `Batsoc` (SOC), `LVolCur` (limits), `BTemp[0]` (max/min temperature) and `BMSpara[0][0]` (number of packs). On profiles where they've been checked, these are the `bank_*` sensors. They're only created when the battery reports at least two packs (once created, they stay and read "unknown" while the bank is short a pack), and are disabled by default, since every pack reports the same values: enable them on one pack, or on a second one as a fallback.

Readings from different packs only match if they're taken at the same moment, because the bank current follows the load. The bank SOC stays close to the average of the packs' own SOCs, but the exact rule isn't known, so it's shown as reported.

### Capacity

The `capacity` sensor ("Capacity reported by BMS") shows the capacity the battery's BMS reports (`BatsocList[0][2]`), which isn't always the nameplate rating. It matches the capacity class the `SubType` seems to encode (e.g. 7353 → 350 Ah, 7500 → 500 Ah, 7204 → 200 Ah), which can be larger than the model's nameplate: e.g. the FLB48314TG1-H (314 Ah, reports 350 Ah), the FLA48460TG2-EU (460 Ah, reports 500 Ah) and the FLA48171-EU (171 Ah, reports 200 Ah).

Read it as the BMS's capacity class; the nameplate rating is in the `rated_capacity` (Ah) and `rated_energy` (kWh) sensors, which come from the catalog. On high-voltage stacks (Type 119), the catalog names the control module rather than the stack, so they keep the profile's name and have no rated sensors.

### Cycle count

The cycle count (`BmsCnt`) depends on the firmware of the battery's WiFi module, not its BMS. The same FLB48314TG1-H packs (BMS firmware M1 203) didn't send it on WiFi firmware 2.10, and do since Felicity updated their WiFi modules to 2.19 in December 2026; a pack on WiFi 2.15 didn't send it either ([#58](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/58)). Felicity updates the WiFi module over its cloud, and the device page shows the current versions (e.g. `M1 203, M2 8, WiFi 2.19`). Without it the `cycle_count` sensor isn't created; it appears on the next reload once the battery starts sending it.

## Profiles

### FLA24100

Type 112 / SubType 6100. 24 V/100 Ah, 8-cell pack.

- **Checked:** temperatures, live against the vendor app.

### FLA24460-EU

Type 112 / SubType 6500. 24 V/460 Ah, 8-cell pack. Reported in [#103](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/103).

- **Checked:** voltage, current, SOC, limits, cell voltages and temperatures, against the vendor app.
- **Cycle count:** wasn't in its report (see [Cycle count](#cycle-count)).
- **Caveat:** the `capacity` sensor reads 500 Ah, while the vendor app and nameplate say 460 Ah (see [Capacity](#capacity)).

### FLA48171-EU

Type 112 / SubType 7204. 51.2 V/171 Ah, 16-cell pack. Reported in [#69](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/69).

- **Checked:** voltage, current, SOC, cycle count, limits, max/min cell and temperatures, against the vendor app.
- **Caveat:** the `capacity` sensor reads 200 Ah, while the vendor app and nameplate say 171 Ah (see [Capacity](#capacity)).

### FLA48460TG2-EU (GT2)

Type 112 / SubType 7500. 48 V/460 Ah, 16-cell pack. Reported in [#50](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/50).

- **Checked:** temperatures, live against the vendor app; [bank values](#bank-values), on a bank of two packs while charging and discharging, against both packs' own currents, limits and temperatures, but not against the vendor app.
- **Caveat:** the `capacity` sensor reads 500 Ah, while the nameplate says 460 Ah (see [Capacity](#capacity)).

### FLB48314TG1-H

Type 112 / SubType 7353. 51.2 V/314 Ah, 16-cell pack. The reference model this integration was built against.

- **Checked:** field names and scaling, live against the same battery's readings from Felicity's cloud API; temperatures, live against the vendor app on two packs; cycle count (sent since its WiFi module went to firmware 2.19), against the vendor app; [bank values](#bank-values), live on a bank of four packs (one FLB48314TG1, three FLB48314TG1-H) while charging and a bank of two FLB48314TG1-H while charging and discharging, against the sum of the packs' own currents and limits, but not against the vendor app.
- **Caveat:** the `capacity` sensor reads 350 Ah, while the vendor app and nameplate say 314 Ah (see [Capacity](#capacity)).

### FLH48100UG1

⚠️ Partial. Type 119 / SubType 201. 51.2 V/100 Ah, 16-cell high-voltage modules, reported in [#108](https://github.com/fabiomatavelli/ha-felicity-solar-local/pull/108). The battery identifies as its FLH48100UCG1 control module (that's the model and serial the Felicity app shows). This profile was called LUX-Y-48100HG01 until [#167](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/167) showed that name belongs to the SubType 200 stack.

- **Tested as:** a 5-module (80-cell) stack.
- **Checked:** bank voltage, SOC/SOH, bank cell-voltage and temperature extrema, their packed module/cell or probe locations (temperature probe positions cross-checked with Felicity Shine on 2026-11-13), one voltage per module, and the 16 Module 1 cell voltages exposed by local WiFi (confirmed via bank-wide extrema in multiple samples).
- **Caveats:** it's **not** a complete 80-cell readout. Individual temperature probes are hidden, and the reported 100 A current limit fields are suppressed because their operational semantics are unverified.
- **Other stack sizes:** the module count comes from the payload (`BMSpara[0][0]`, shown in the app as "Series And Parallel Quantity"), with up to 16 module voltage sensors created only for the modules present. On this model only a 5-module stack has been tested, so other sizes are best-effort (see [#113](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/113)).

### FLH48100UG2

Type 119 / SubType 202. High-voltage stack of FLH48100UMG2 modules (51.2 V/100 Ah, 16 cells each), reported in [#168](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/168). The battery identifies as its FLH48100UCG2 control module.

- **Tested as:** a 6-module (96-cell) stack, 307.2 V/100 Ah (30.72 kWh).
- **Checked:** voltage, current, power, capacity, bank temperature extrema with their module/probe positions, the min cell voltage and its position, the 6 module voltages, the module count and voltage limits, against the vendor app. The app's SOC (1 % lower) and max-cell position lagged the payload, because the app aggregates its data with a delay.
- **Caveats:** it has the same payload layout as the [FLH48100UG1](#flh48100ug1), so it shares its sensors and limits. It's **not** a complete cell readout: the 16 cell voltages are Module 1's only, individual temperature probes are hidden, and current limits are suppressed (100 A in the app).

### LUX-E-48100LG03

Type 112 / SubType 7100. 48 V/100 Ah, 16-cell pack. Reported in [#59](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/59).

- **Checked:** voltage, current, SOC and temperatures, against the vendor app.
- **Also seen:** the FLB48100WG1-H (51.2 V/100 Ah, 16-cell pack, [#118](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/118)). Its payload matched the mapping, but it hasn't been cross-checked against the vendor app.

### LUX-E-48250LG03

Type 112 / SubType 7250. 48 V/250 Ah, 16-cell pack. Reported in [#73](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/73).

- **Checked:** voltage, current, SOC, capacity, limits, cell voltages and temperatures, against the vendor app.
- **Cycle count:** wasn't in its report (see [Cycle count](#cycle-count)).
- **Also verified:** the FLA48200-P (51.2 V/205 Ah, 16-cell pack, [#129](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/129)). Its owner confirmed voltage, current, SOC, cell voltages, temperatures and limits against the vendor app. Its `capacity` sensor reads 250 Ah, the SubType's capacity class, while `rated_capacity` shows the 205 Ah nameplate (see [Capacity](#capacity)).

### LUX-X-96050HG01

Type 119 / SubType 101. High-voltage stack, reported in [#122](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/122). The battery identifies as its LUX-X-96050HCG01 controller.

- **Tested as:** a 614.4 V/50 Ah (30.72 kWh) stack that the BMS reports as 12 modules of 16 cells.
- **Checked:** voltage, current (the battery's raw sign is negative while discharging; the integration inverts it by default), SOC, capacity, bank temperature and cell-voltage extrema with their module/probe or cell positions, module voltages and voltage limits, against the vendor app.
- **Caveats:** it has the same payload layout as the [FLH48100UG1](#flh48100ug1), so it shares its sensors and limits. It's **not** a complete cell readout: the 16 cell voltages are Module 1's only, individual temperature probes are hidden, and current limits are suppressed.

### LUX-Y-48100HG01

Type 119 / SubType 200. High-voltage stack of 51.2 V/100 Ah, 16-cell modules, reported in [#167](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/167). The battery identifies as its LUX-Y-48100HCG01 control module.

- **Tested as:** a 12-module (192-cell) stack, 641 V/100 Ah (61.44 kWh).
- **Checked:** voltage, current, SOC, capacity, bank temperature and cell-voltage extrema with their module/probe or cell positions, the 12 module voltages, the module count and voltage limits, against the vendor app.
- **Caveats:** it has the same payload layout as the [FLH48100UG1](#flh48100ug1), so it shares its sensors and limits. It's **not** a complete cell readout: the 16 cell voltages are Module 1's only, individual temperature probes are hidden, and current limits are suppressed (100 A in the app).

### LUX-Y-48300LG01

Type 112 / SubType 7300. 48 V/300 Ah, 16-cell pack. Reported in [#42](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/42) as an FLA48300; the label says LUX-Y-48300LG01.

- **Checked:** field scaling, including cycle count, live against the vendor app.
- **Also seen:** the FLA48280-EU (51.2 V/280 Ah, 16-cell pack, [#132](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/132)). Its payload matched the mapping, but it hasn't been cross-checked against the vendor app, and its WiFi module (firmware 2.10) didn't send the cycle count (see [Cycle count](#cycle-count)). Its `capacity` sensor reads 300 Ah, while `rated_capacity` shows the 280 Ah nameplate (see [Capacity](#capacity)).
- **Bank values:** checked on a bank of four FLA48280-EU packs while discharging, read within 0.15 s, but not against the vendor app ([#132](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/132)). The bank current was within 0.2 A of the sum of the packs' own, the limits were their sum and `BTemp[0]` their highest and lowest probe. See [Bank values](#bank-values).
