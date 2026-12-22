# AGENTS.md

Guidance for AI coding agents working in this repository.

## What this repo is

A Home Assistant HACS integration (`custom_components/felicity_solar_local`) that polls
Felicity Solar batteries over a local TCP/JSON protocol (port `53970`). See `README.md` for
the protocol summary and `custom_components/felicity_solar_local/profiles.py` for the
verified field mapping/scaling - that file's module docstring and the live-validation notes
in `docs/verified-profiles.md` are the source of truth for what each device field means. Don't re-derive
scaling from guesswork; if a field's meaning isn't already documented there, treat it as
unverified and route it through the raw-data diagnostic sensor rather than inventing a scale.

## Commit style

Every commit, in this repo without exception, uses **Conventional Commits**:
`<type>[optional scope]: <description>` (e.g. `feat(sensor): add cell temperature sensors`,
`fix(api): handle null Batt[2][0] from firmware`). This isn't optional formatting - it's what
`release-please` (`.github/workflows/release-please.yml`) parses to compute version bumps and
changelogs. A `fix:` commit bumps patch, `feat:` bumps minor, a `BREAKING CHANGE:` footer
bumps major.

## Workflow

Never commit or push directly to `main`. Create a branch and open a PR (`gh pr create`) so the
maintainer can review before merging - even for changes that are already tested and CI-green.
This is also what the repo's CI is built around: `edge-prerelease.yml` republishes a single
rolling `edge` prerelease on every push to `main` (not per-PR, to avoid an ever-growing pile
of stale tags), and `commitlint.yml` checks the PR title against Conventional Commits (which matters
since a squash-merge uses the PR title as the commit `release-please` sees on `main`).

## Before committing

- `ruff check .` and `ruff format --check .` must pass.
- `pytest --cov` must pass (`pip install -r requirements-test.txt` first); CI fails if coverage drops below the `fail_under` set in `pyproject.toml`.
- Never commit real LAN IP addresses, hostnames, or credentials. Tests and fixtures use
  `tests/fixtures/sample_response.json` (a real but non-identifying device payload) and
  placeholder IPs like `192.168.1.50` - not anyone's actual network.

## Adding support for a new battery model

Don't modify `FLB48314TG1H_PROFILE`'s scaling to "probably also work" for another model.
Instead add a new `BatteryProfile` to `PROFILES` in `profiles.py`, matched by that model's own
`Type`/`SubType` codes, with `confidence="verified"` only once its fields have actually been
cross-checked (e.g. against that model's cloud-reported values, the way FLB48314TG1-H was).
`coordinator.py` and `sensor.py` need no changes for this - `select_profile()` is the only
dispatch point.

Keep model entries sorted by their identifier, inserting new ones in place rather than at the end: the profile constants and the `PROFILES` tuple in `profiles.py` (e.g. `FLA24100_PROFILE`, `FLA24460_EU_PROFILE`, ..., `LUX_E_48250LG03_PROFILE`), the battery fixtures in `tests/conftest.py`, and the parametrized fixture lists in `tests/test_profiles.py` (after `sample_response`, which stays first as the reference payload). The order is cosmetic: each profile matches a unique `Type`/`SubType`.

### Model documentation

- `docs/supported-models.md` is generated from `models.json` and `profiles.py`: never edit it by hand. Run `python3 scripts/render_models_doc.py` after changing either one; `tests/test_render_models_doc.py` fails while it's out of date.
- A model is listed as verified only if it's in `VERIFIED` in `scripts/render_models_doc.py` (catalog name, with its `Type`/`SubType`). Add it only when that exact model's readings were compared with the vendor app or cloud. A matching payload, or sharing a SubType with a verified model, isn't enough.
- `docs/verified-profiles.md` holds the notes, by hand: one `###` section per profile, titled with the profile's `name`, with the issue, what was checked, other models seen and caveats.
- `PRODUCT_PAGES` in `scripts/render_models_doc.py` links a model to its official product page. Add an entry only if the page is for that exact model, or names it as part of the product.
- The README table only lists the verified models, with a link to those notes. Keep the notes out of it.

### Model names

Spell model names exactly as Felicity does, from the battery's label or the official product page (e.g. https://eu.felicitysolar.com/product/flb48314tg1-h/), not as the reporter typed them: issue titles and descriptions often use variants like `Lux-e 48100LG03` or `LuxY FLA48300`.

- Keep the official casing and hyphens: `LUX-E-48100LG03`, `LUX-E-48250LG03`, `LUX-Y-48300LG01`, `FLA48171-EU`.
- LUX-E and LUX-Y are Felicity series, not separate brands, so don't call them "branded" packs.
- If a model is also known by another name (e.g. an older designation the reporter used first), put the official name first and the alias in parentheses in the README, e.g. `LUX-Y-48300LG01 (FLA48300)`.
- In the README "Battery model support" table, write the model name alone, without a `Felicity Solar` prefix: every battery here is a Felicity one.
- Each profile's section in `docs/verified-profiles.md` describes the pack in the same format: nominal voltage, capacity and cell count, e.g. `48 V/100 Ah, 16-cell pack.` or `24 V/100 Ah, 8-cell pack.`. Take the voltage and capacity from the label or product page (some models are listed as 51.2 V, e.g. `FLA48171-EU`), not from the payload: if `BatsocList[0][2]` disagrees with the nameplate, use the nameplate value and document the mismatch as a caveat. Such a mismatch is expected, not a scaling bug: the BMS reports the capacity class encoded in the `SubType` (e.g. 7353 → 350 Ah), which can be larger than the nameplate, so don't "fix" it in the parser (see the capacity note in `parse_common()` and `docs/verified-profiles.md`).
- Keep the battery rows of that table, and the profile sections in `docs/verified-profiles.md`, sorted alphabetically by model name, and insert new models in their sorted position rather than at the end. The "Felicity inverters" and "Other Felicity WiFi batteries" rows always stay last.
- Use the same spelling everywhere it's shown: the profile's `name` (Home Assistant's device model), the README support table, `docs/verified-profiles.md`, `tests/conftest.py` fixture docstrings and code comments. Python identifiers and fixture file names use the snake/upper-case form (`LUX_E_48100LG03_PROFILE`, `lux_e_48100lg03_response.json`).
- Name shared logic after the payload layout (`Type`/`SubType`), not after a model: a parser or sensor set that several profiles use is `parse_hv_119`/`_HV_119_SENSORS`, not `parse_lux_y_48100hg01`. The model name lives in the profile's `name` and constant, its `docs/verified-profiles.md` section and its fixture, so a rename only touches those.
- Changing a profile's `name` later is safe: it's display-only (device model, entity attribute, diagnostics), and entity unique IDs don't depend on it.

## Requesting a new battery profile (no code)

If the user wants support for their battery model but doesn't want to write the profile themselves, don't open a PR - help them open a "battery profile request" issue instead, by following `.agents/skills/request-battery-profile/SKILL.md` (read it directly if your agent doesn't load skills automatically). In short: get the complete payload from the integration's diagnostics download (preferred - no extra tooling, already redacted) or `python3 scripts/probe.py --report <ip>`, check the model isn't already in `PROFILES`, fill in the model name and vendor-app readings, and only run `gh issue create` after the user confirms the final body.

## Translations

`strings.json` is the source of truth. Any change to it must be mirrored in `translations/en.json` (identical copy) and in every other `translations/*.json` (same keys, same `{placeholders}`, translated text) - `tests/test_translations.py` enforces this. File names use Home Assistant's language codes (`pt-BR`, `pt`, `es`, `de`, `fr`, `it`), not `pt-PT`/`es-ES`.

## Architecture pointers

- `api.py` - the TCP client only. No Home Assistant imports; keep it that way so
  `scripts/probe.py` can stay a standalone stdlib script mirroring the same protocol logic.
- `profiles.py` - field mapping/scaling per model. No I/O.
- `coordinator.py` - one `FelicityLocalCoordinator` per config entry (= one battery).
- `sensor.py` - builds entities from `coordinator.data.profile.sensors`, plus one always-on
  raw-data diagnostic sensor.
