# Changelog

## [1.17.2](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.17.1...v1.17.2) (2027-01-02)


### Bug Fixes

* **models:** update Felicity model catalog to 1.1.135 ([#175](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/175)) ([fe884f6](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/fe884f6a45135948b683b11b20a9b232552c6002))

## [1.17.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.17.0...v1.17.1) (2026-12-26)


### Bug Fixes

* **models:** update Felicity model catalog to 1.1.134 ([#172](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/172)) ([442eb94](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/442eb94401b02a805fcc5156e23c9cc93fdffacb))

## [1.17.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.16.0...v1.17.0) (2026-12-22)


### Features

* **profiles:** add verified LUX-Y-48100HG01 (SubType 200) and FLH48100UG2 (SubType 202), rename SubType 201 to FLH48100UG1 ([#169](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/169)) ([f94e433](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/f94e433873b9c6eab510a2c64f792ee109aab6df))

## [1.16.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.15.0...v1.16.0) (2026-12-21)


### Features

* add a problem binary sensor for battery faults ([#153](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/153)) ([cb354fb](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/cb354fbe659827e0de6e6cfcf9a5efa52ce00035))
* **config_flow:** add the battery's MAC address from DHCP discovery ([#163](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/163)) ([30536ae](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/30536aef5920f5bb1464f8d6b4ccf51858b9e3f3))
* **profiles:** add bank values to the LUX-Y-48300LG01 (SubType 7300) ([#161](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/161)) ([d543bbe](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/d543bbe88fb0250ac70fd11dde98bdb1760e878e))
* **sensor:** add a Wi-Fi signal sensor ([#160](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/160)) ([63b14b9](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/63b14b99246cc65e81c38ff3f928d037d3dc1027))
* **sensor:** rename Capacity to Capacity reported by BMS ([#156](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/156)) ([60d66fc](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/60d66fce97db69345c55c71d2544fb2dee6fde15))
* **sensor:** show the serial number on the device page instead of as a sensor ([#152](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/152)) ([ec6330e](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/ec6330e4a73d243234faf3785a3eeb62a7a3f048))
* **sensor:** show the Type/SubType codes as the device's model ID ([#157](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/157)) ([b8c9c1c](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/b8c9c1c5e567e53f727a4a3ea31c11b48716b5bb))


### Bug Fixes

* **api:** reject readings where the pack's own voltage is zero ([#155](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/155)) ([cea7c88](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/cea7c885703e172e1f10a37bd768fe7e26c63833))
* **config_flow:** discover batteries that announce themselves as Bouffalolab_BL602 ([#159](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/159)) ([c800533](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/c800533eef39f7828cd7677ac3be1d374454126d))
* **config_flow:** reload once after reconfiguring a battery ([#164](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/164)) ([dd6ea0b](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/dd6ea0b2db1302655898c1a25cea7e5b4bd7fa7f))

## [1.15.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.14.0...v1.15.0) (2026-12-20)


### Features

* **sensor:** add bank sensors for parallel FLA48460TG2 packs ([#150](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/150)) ([c1f0551](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/c1f055130162f4c33a4be5f6b4078bbf0c9d0314))
* **sensor:** add bank sensors for parallel FLB48314TG1 packs ([#146](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/146)) ([bfae345](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/bfae345d48e77d6fece1bc936c3e23693d5467dc))

## [1.14.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.13.0...v1.14.0) (2026-12-19)


### Features

* **sensor:** add a heating state sensor for self-heating packs ([#141](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/141)) ([767097c](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/767097c8b1c5d12d4e2d2b17be373203ada1f3f2))

## [1.13.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.12.1...v1.13.0) (2026-12-19)


### Features

* **profiles:** identify the exact model, rated capacity and energy from Felicity's product catalog ([#132](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/132)) ([#134](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/134)) ([2e9a6dd](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/2e9a6ddbe1d3dc7a819ba6410594ac6bc0173532))


### Bug Fixes

* **models:** keep product codes Felicity drops from its catalog ([#137](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/137)) ([478b31d](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/478b31d5c6bd5575483d1922e672670572c4e9e7))
* **profiles:** name the SubType 7500 profile FLA48460TG2-EU ([#138](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/138)) ([8f7acd0](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/8f7acd04a0f89691e41dd81010cb59ff8c9e9a15))

## [1.12.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.12.0...v1.12.1) (2026-12-15)


### Bug Fixes

* **profiles:** read raw -1 as -0.1 instead of unknown and name FLA48200-P ([#129](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/129)) ([#130](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/130)) ([a75a361](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/a75a361da4fd37b214c816ba4e0a36ef76e24d55))

## [1.12.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.11.0...v1.12.0) (2026-11-30)


### Features

* **profiles:** add verified LUX-X-96050HG01 (SubType 101) profile ([#122](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/122)) ([#123](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/123)) ([7682569](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/7682569209819cd13669081bda220c8b6a6f1d3f))

## [1.11.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.10.0...v1.11.0) (2026-11-15)


### Features

* **profiles:** name FLB48100WG1-H alongside LUX-E-48100LG03 (SubType 7100) ([#118](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/118)) ([#119](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/119)) ([95ad968](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/95ad968016be0b6625371507e5c422af103234ae))


### Bug Fixes

* **profiles:** read LUX-Y-48100HG01 module count from BMSpara ([#116](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/116)) ([06886bf](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/06886bf1798eea065a73cbe3a2db89d142f0449d)), closes [#113](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/113)

## [1.10.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.9.0...v1.10.0) (2026-11-13)


### Features

* add Felicity LUX-Y-48100HG01 high-voltage battery support (Type 119 / SubType 201) ([#108](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/108)) ([7ddd3bc](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/7ddd3bc7dc18485647bc21d8c4914c6ed65b4e9e))

## [1.9.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.8.0...v1.9.0) (2026-11-12)


### Features

* **profiles:** add verified FLA24460-EU (SubType 6500) profile ([#103](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/103)) ([#107](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/107)) ([3efcf5f](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/3efcf5fcf8aa627e3f44ec6b9b333a0b4197601d))

## [1.8.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.7.0...v1.8.0) (2026-11-08)


### Features

* **config_flow:** discover batteries via DHCP hostname ([#104](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/104)) ([77d7d82](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/77d7d822963a7c11c25f04d8e02985fa374118db))

## [1.7.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.6.1...v1.7.0) (2026-11-06)


### Features

* **config_flow:** add per-field help text to the setup step ([#102](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/102)) ([85a7cfd](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/85a7cfd50dc6149d1453d692ef1047fcfd76bffb))
* **config_flow:** add reconfigure flow for host/port changes ([#96](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/96)) ([efdf2c1](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/efdf2c16a5d9f1deeebcea9556d46c07b3343490))
* declare bronze integration quality scale ([#97](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/97)) ([dc56ede](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/dc56edec21e8ac565507981779879cffdd61adb6))
* **translations:** add Ukrainian and Russian translations ([#100](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/100)) ([e30e2f7](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/e30e2f74426ee6792cc13eea5bfcf8047301166c))

## [1.6.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.6.0...v1.6.1) (2026-10-14)


### Bug Fixes

* **profiles:** name the SubType 7300 profile LUX-Y-48300LG01 ([#42](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/42)) ([#81](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/81)) ([5d53412](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/5d5341213a0bb67d7c9b25fd80bfc92883937934))
* **profiles:** read temperatures from BtemList on every model ([#84](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/84)) ([750b363](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/750b3630e2d73ab15dd54dc738d940ddfe574992))
* **sensor:** disable the device timestamp sensor by default ([#87](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/87)) ([65f9fdb](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/65f9fdbd311edcd0f3753e3de86d8de7e6845134))

## [1.6.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.5.0...v1.6.0) (2026-10-05)


### Features

* **profiles:** add verified Lux-e 48250LG03 (SubType 7250) profile ([#73](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/73)) ([#76](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/76)) ([45856a7](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/45856a774d4a4f85a8e715f3d9ee2879ad8b1220))

## [1.5.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.4.1...v1.5.0) (2026-10-03)


### Features

* **profiles:** add verified FLA48171-EU (SubType 7204) profile ([#69](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/69)) ([#70](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/70)) ([be87e7b](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/be87e7b033fcb56eaca73133628fcc0bf6a62c8b))

## [1.4.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.4.0...v1.4.1) (2026-09-27)


### Bug Fixes

* tell inverter owners the integration only supports batteries ([#65](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/65)) ([c1813e5](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/c1813e5f5cea6998199e62502ab33aa0e1ba6b57))

## [1.4.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.3.0...v1.4.0) (2026-09-27)


### Features

* **profiles:** add verified Lux-e 48100LG03 (SubType 7100) profile ([#59](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/59)) ([#60](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/60)) ([45cff94](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/45cff94772667f7d9b7fce3f551e0d5c18490159))
* show battery firmware versions on the device and in diagnostics ([#62](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/62)) ([455d42a](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/455d42a32eb70fb2f23d1627feafe0a010478cff)), closes [#58](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/58)


### Bug Fixes

* **sensor:** skip cycle count sensor when the firmware doesn't report it ([#61](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/61)) ([3dde4aa](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/3dde4aabb7ea3c0e7665056ff25440c2a8628784)), closes [#58](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/58)

## [1.3.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.2.0...v1.3.0) (2026-09-26)


### Features

* guide users with unrecognized models to request a profile from Home Assistant ([#55](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/55)) ([7133575](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/71335751f061f47215a4710f406118b3709fe4e0))
* **i18n:** add pt-BR, pt, es, de, fr and it translations ([#56](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/56)) ([dffe5ce](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/dffe5ce293d5a4a33bf2c74d66440f7820f78eea))
* let users request a battery profile via issue ([#51](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/51)) ([8ccf96e](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/8ccf96e5ec8c453b45bd4dff3e95393f1d5e9f1f))
* **profiles:** add verified FLA48460TG2 (GT2, SubType 7500) profile ([#50](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/50)) ([#53](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/53)) ([3bf7c49](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/3bf7c49c0a9f180914323b7d6a5de1d61382ea89))


### Bug Fixes

* **sensor:** report max/min voltage cell numbers 1-based ([#54](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/54)) ([89e089d](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/89e089dfd28f574235d7e2c00c004cce3359a9ba))

## [1.2.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.1.0...v1.2.0) (2026-09-10)


### Features

* **profiles:** add battery cycle count sensor ([#45](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/45)) ([e01c90c](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/e01c90c58282a87d955793013463271964ebb341))

## [1.1.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v1.0.0...v1.1.0) (2026-09-10)


### Features

* **profiles:** add best-effort FLA48300 (Type=112, SubType=7300) profile ([#43](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/43)) ([7f136e5](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/7f136e50179adec191aea348b64aa5ea66beffb8))

## [1.0.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.5.2...v1.0.0) (2026-08-29)


### ⚠ BREAKING CHANGES

* Home Assistant 2026.3.0 is now the minimum supported version. Installs on 2025.1.0 through 2026.2.x are no longer supported.

### Features

* require Home Assistant 2026.3.0 or newer ([#34](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/34)) ([47eb236](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/47eb236c2a2e0fb251b9aebec934774abf4bc1d6))

## [0.5.2](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.5.1...v0.5.2) (2026-08-29)


### Bug Fixes

* **diagnostics:** redact device serial from parsed_data ([#33](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/33)) ([91f816d](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/91f816d5ac4d79edc29cf18beec8a8d9efe08459))

## [0.5.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.5.0...v0.5.1) (2026-07-23)


### Bug Fixes

* **ci:** drop unneeded brands ignore from hacs validation ([#22](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/22)) ([8382189](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/83821892a16fad2e94683bd91f02e3024814e505))

## [0.5.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.4.0...v0.5.0) (2026-07-22)


### Features

* **profiles:** add verified FLA24100 (Type=112, SubType=6100) profile ([#20](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/20)) ([78687e0](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/78687e0f1e6fa7bce858294cecbdb5925bdccf40))

## [0.4.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.3.0...v0.4.0) (2026-07-15)


### Features

* **coordinator:** invert current/power sign to match HA battery convention ([#18](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/18)) ([14a5d58](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/14a5d58642f15e85083f7e8ed64df29010219826))
* **sensor:** add aggregated max/min battery temperature sensors ([#16](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/16)) ([65db195](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/65db195a4b8ea2be4dfd25c225e37830ff34290e))

## [0.3.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.2.1...v0.3.0) (2026-07-13)


### Features

* **sensor:** add device timestamp sensor with correct timezone ([#10](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/10)) ([5424fd7](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/5424fd7cda5ba053b6432bff91f77ca0ee6e91dc))
* **sensor:** make the raw data sensor opt-in, off by default ([#8](https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/8)) ([500d5d0](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/500d5d00129fae6a741af0cf0b4425b44f909701))

## [0.2.1](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.2.0...v0.2.1) (2026-07-12)


### Bug Fixes

* use literal state text instead of [%key:%] references ([32fc3d3](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/32fc3d3817a645064c6cdbe3bc400ca3eb3de9e2))
* use literal state text instead of [%key:%] references ([9591f25](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/9591f252f5faa3a69e7d82e017c5aec09e18b3e1))

## [0.2.0](https://github.com/fabiomatavelli/ha-felicity-solar-local/compare/v0.1.0...v0.2.0) (2026-07-12)


### Features

* **api:** add configurable persistent TCP connection ([d586459](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/d5864595fe34dc5ab74a951bbf1eb473b184f428))
* default to a persistent connection with faster polling and OS keepalive ([b6bb290](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/b6bb29070d1617e8c511650c4dea9134c32ddbf1))
* default to a persistent connection with faster polling and OS keepalive ([ec9f23f](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/ec9f23fc6b2a265d5f9e80f54725997f9829de4f))
* **profiles:** add charging_state enum sensor decoded from Bstate ([83c1b35](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/83c1b35d4895cc86e1d89d6820c60b6d7c6f83b8))
* **profiles:** add charging_state enum sensor decoded from Bstate ([5728529](https://github.com/fabiomatavelli/ha-felicity-solar-local/commit/572852920810264bda301ca396f3a8d1de3b268b))

## 0.1.0 (2026-07-12)


### Features

* add integration brand icon and tested-models table ([c77319e](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/c77319ebe9b9223b5ec5652963cba37854e95c8d))
* initial Felicity Solar Local integration ([70513bb](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/70513bb21ab8970aa40ce2b56a3c3233222580cf))


### Bug Fixes

* correct CI validation failures ([8e97829](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/8e97829299f3f442f2c3c0284b3dc103c74913c4))
* force initial release to 0.1.0 instead of release-please's default 1.0.0 ([4777377](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/4777377abd20ab1a4e070091699ab22ebb749446))
* seed release-please manifest at 0.0.0 instead of 0.1.0 ([9d242be](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/9d242be0fb2212e012c241823293d6e2145e8641))
* **test:** drop flaky Python 3.12 CI job and fix connection-refused test ([49f33bc](https://github.com/fabiomatavelli/felicity_solar_local_hacs/commit/49f33bc5d242a16e04560a08ef0657845fdf00e8))
