"""Tests for the serial number -> catalog model lookup."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.felicity_solar_local import models
from custom_components.felicity_solar_local.models import CatalogModel, lookup_model


def _raw(serial: object, type_code: int = 112, subtype_code: int = 7300) -> dict[str, object]:
    return {"Type": type_code, "SubType": subtype_code, "DevSN": serial}


def test_lookup_matches_product_code_prefix() -> None:
    assert lookup_model(_raw("074504828012345678")) == CatalogModel(
        "0745048280", "FLA48280-EU", 280, 14.3
    )


def test_lookup_prefers_the_longest_product_code(monkeypatch: pytest.MonkeyPatch) -> None:
    short = CatalogModel("071004810", "SHORT", 100, None)
    long = CatalogModel("0710048100", "LONG", 100, None)
    monkeypatch.setattr(models, "_MODELS", {(112, 1): (long, short)})

    assert lookup_model(_raw("071004810012345678", subtype_code=1)) is long
    assert lookup_model(_raw("071004810999999999", subtype_code=1)) is short


def test_catalog_is_sorted_longest_code_first() -> None:
    for group in models._MODELS.values():
        lengths = [len(m.product_code) for m in group]
        assert lengths == sorted(lengths, reverse=True)


def test_lookup_stays_within_the_subtype() -> None:
    # 0745048280 is the FLA48280-EU's code, but only within Type 112 / SubType 7300.
    assert lookup_model(_raw("074504828012345678", subtype_code=7353)) is None


@pytest.mark.parametrize("serial", [None, "**REDACTED**", 745048280, "", "9999999999"])
def test_lookup_without_a_matching_serial(serial: object) -> None:
    assert lookup_model(_raw(serial)) is None


def test_catalog_file_is_well_formed() -> None:
    catalog = json.loads((Path(models.__file__).parent / "models.json").read_text(encoding="utf-8"))
    codes = [row[2] for row in catalog["models"]]

    assert catalog["catalog_version"] == models.CATALOG_VERSION
    assert len(codes) == len(set(codes))
    assert {row[0] for row in catalog["models"]} <= {112, 119}
    assert all(row[4] > 0 for row in catalog["models"])


def test_retired_product_code_still_matches() -> None:
    # Felicity's catalog replaced the FLA48500's 0726048500 with 0796048500; batteries
    # sold under the old code keep their serial, so models.json keeps both.
    assert lookup_model(_raw("072604850012345678", subtype_code=7500)).model == "FLA48500"
    assert lookup_model(_raw("079604850012345678", subtype_code=7500)).model == "FLA48500"
