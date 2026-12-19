"""Tests for the standalone scripts/render_models_doc.py helper."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from custom_components.felicity_solar_local.profiles import PROFILES

_SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "render_models_doc.py"


@pytest.fixture(scope="module")
def script() -> ModuleType:
    # scripts/ isn't a package - load the file directly, the same way it's run.
    spec = importlib.util.spec_from_file_location("render_models_doc", _SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def catalog(script: ModuleType) -> dict[str, Any]:
    return json.loads((script.COMPONENT / "models.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def profiles(script: ModuleType) -> dict[tuple[int, int], str]:
    return script.read_profiles((script.COMPONENT / "profiles.py").read_text(encoding="utf-8"))


def test_profiles_parsed_from_source_match_the_real_ones(
    profiles: dict[tuple[int, int], str],
) -> None:
    assert profiles == {(p.type_code, p.subtype_code): p.name for p in PROFILES}


def test_committed_document_is_up_to_date(
    script: ModuleType, catalog: dict[str, Any], profiles: dict[tuple[int, int], str]
) -> None:
    assert script.OUTPUT.read_text(encoding="utf-8") == script.render(catalog, profiles), (
        "Run python3 scripts/render_models_doc.py"
    )


def test_checked_models_are_in_the_catalog_and_have_a_profile(
    script: ModuleType, catalog: dict[str, Any], profiles: dict[tuple[int, int], str]
) -> None:
    checked = script.VERIFIED | script.PARTIAL
    assert checked <= {(row[0], row[1], row[3]) for row in catalog["models"]}
    codes = {entry[:2] for entry in checked}
    assert codes <= set(profiles)
    # A best-effort profile may have no checked model yet.
    assert {(p.type_code, p.subtype_code) for p in PROFILES if p.confidence == "verified"} <= codes


def test_product_pages_are_for_catalog_models(script: ModuleType, catalog: dict[str, Any]) -> None:
    assert set(script.PRODUCT_PAGES) <= {row[3] for row in catalog["models"]}


def test_every_profile_has_its_notes(
    script: ModuleType, profiles: dict[tuple[int, int], str]
) -> None:
    notes = (script.ROOT / "docs" / "verified-profiles.md").read_text(encoding="utf-8")
    headings = {line[4:] for line in notes.splitlines() if line.startswith("### ")}
    assert set(profiles.values()) <= headings


def test_product_codes_of_one_model_share_a_row(script: ModuleType) -> None:
    catalog = {
        "catalog_version": "1.0.0",
        "models": [
            [112, 7353, "01", "FLB48314TG1-H", 314, 16.0],
            [112, 7353, "02", "Twin", 100, None],
            [112, 7353, "03", "Twin", 300, 5.12],
            [112, 9999, "04", "Other", 50, None],
        ],
    }
    text = script.render(catalog, {(112, 7353): "FLB48314TG1-H"})

    page = "https://eu.felicitysolar.com/product/flb48314tg1-h/"
    assert f"| [FLB48314TG1-H]({page}) | 314 Ah | 16 kWh | ✅ Verified |" in text
    assert "| Twin | 100 / 300 Ah | 5.12 kWh | 🟢 Expected to work |" in text
    assert "| Other | 50 Ah | — | ⚪ Untested |" in text
    assert text.count("| Twin |") == 1
