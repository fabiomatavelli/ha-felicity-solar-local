"""Exact battery model and nameplate rating, from the serial number's product code.

One ``Type``/``SubType`` pair covers many Felicity models (SubType 7300 alone: the
LUX-Y-48300LG01, FLA48280-EU, FLB48280TG1-H and more, rated 279 to 300 Ah), so the profile
that parses the payload can't tell them apart. Felicity tells them apart by the serial: a
model's ``DevSN`` starts with its product code (9 or 10 digits), unique within the
``Type``/``SubType`` group.

``models.json`` is Felicity's own product catalog, trimmed to the battery groups (``Type``
112 and 119) and the fields used here. ``scripts/update_models.py`` regenerates it from
Felicity's public API, and a scheduled workflow opens a pull request when it changes. Codes
Felicity drops from its catalog are kept: batteries already sold keep their serial.

On ``Type`` 119 (high-voltage stacks) the product code names the control module, not the
stack (issues #108 and #122), so ``profiles.parse_common`` only uses the match on ``Type``
112. Diagnostics still report it for every battery.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, NamedTuple


class CatalogModel(NamedTuple):
    """One model from Felicity's product catalog."""

    product_code: str
    model: str
    rated_capacity: int  # Ah, from the nameplate
    rated_energy: float | None  # kWh, from the nameplate; not listed for every model


def _load() -> tuple[str, dict[tuple[int, int], tuple[CatalogModel, ...]]]:
    catalog = json.loads((Path(__file__).parent / "models.json").read_text(encoding="utf-8"))
    groups: dict[tuple[int, int], list[CatalogModel]] = {}
    for type_code, subtype_code, *model in catalog["models"]:
        groups.setdefault((type_code, subtype_code), []).append(CatalogModel(*model))
    # Longest code first: codes can be prefixes of each other (071004810 vs 0710048100).
    return catalog["catalog_version"], {
        key: tuple(sorted(models, key=lambda m: len(m.product_code), reverse=True))
        for key, models in groups.items()
    }


# Loaded at import time, which Home Assistant does outside the event loop.
CATALOG_VERSION, _MODELS = _load()


def lookup_model(raw: dict[str, Any]) -> CatalogModel | None:
    """The catalog model whose product code the payload's ``DevSN`` starts with, if any."""
    serial = raw.get("DevSN")
    if not isinstance(serial, str):
        return None
    for model in _MODELS.get((raw.get("Type"), raw.get("SubType")), ()):
        if serial.startswith(model.product_code):
            return model
    return None
