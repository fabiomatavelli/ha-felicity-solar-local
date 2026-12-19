#!/usr/bin/env python3
"""Regenerate the battery model catalog from Felicity Solar's product catalog.

Standalone (stdlib-only). Felicity's public API hands out a "product package": every device
group by ``Type``/``SubType``, each with the models in it, keyed by a product code that the
model's serial number (``DevSN``) starts with. This keeps only the battery groups
(``Type`` 112 and 119) and the fields the integration uses, and writes them to
``custom_components/felicity_solar_local/models.json``.

Usage: python3 scripts/update_models.py [--check] [--summary FILE]

``--check`` writes nothing and exits 1 if the battery models changed. Codes Felicity drops
from its catalog are kept (see ``keep_removed``): batteries already sold keep their serial.
``--summary`` writes a Markdown list of the models added and changed, for the pull request
the scheduled workflow (``.github/workflows/update-models.yml``) opens.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

PACKAGE_URL = "https://shine-api.felicitysolar.com/app/base/check_product_package_update"
BATTERY_TYPES = {112, 119}
OUTPUT = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "felicity_solar_local"
    / "models.json"
)

Row = tuple[int, int, str, str, int, float | None]


def _post_json(url: str, body: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "source": "ANDROID", "lang": "en_US"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def fetch_catalog() -> dict[str, Any]:
    """Return the current product package, with its ``packageVersion``."""
    reply = _post_json(PACKAGE_URL, {"id": "0"})
    info = reply.get("data") or {}
    if reply.get("code") != 200 or not info.get("fileUrl"):
        raise RuntimeError(f"Unexpected product package reply: {reply}")
    with zipfile.ZipFile(io.BytesIO(_download(info["fileUrl"]))) as archive:
        names = [n for n in archive.namelist() if n.endswith(".json")]
        if len(names) != 1:
            raise RuntimeError(f"Expected one JSON file in the package, got {names}")
        catalog = json.loads(archive.read(names[0]))
    catalog["packageVersion"] = info.get("packageVersion") or catalog.get("packageVersion")
    return catalog


def _positive(value: Any, cast: Callable[[Any], float]) -> Any:
    """``value`` as ``cast`` (int or float), or None unless it's a positive number."""
    try:
        number = cast(value)
    except TypeError, ValueError:
        return None
    return number if number > 0 else None


def extract_models(catalog: dict[str, Any]) -> list[Row]:
    """Battery models as ``(type, subtype, product_code, model, rated_ah, rated_kwh)`` rows.

    Models without a usable capacity (the catalog has placeholders such as ``"unknow"``)
    are dropped: a model name alone isn't worth a row.
    """
    rows: dict[str, Row] = {}
    for group in catalog.get("productPackageDetailList") or []:
        try:
            type_code = int(group.get("typeCode"))
            subtype_code = int(group.get("subTypeCode"))  # 0 is a real SubType
        except TypeError, ValueError:
            continue
        if type_code not in BATTERY_TYPES:
            continue
        for model in group.get("modelList") or []:
            code = str(model.get("productCode") or "").strip()
            name = str(model.get("deviceModel") or "").strip()
            rated_ah = _positive(model.get("capacity"), int)
            if not code or not name or rated_ah is None:
                continue
            rows.setdefault(
                code,
                (
                    type_code,
                    subtype_code,
                    code,
                    name,
                    rated_ah,
                    _positive(model.get("ratedEnergy"), float),
                ),
            )
    return sorted(rows.values())


def keep_removed(current: list[Row], upstream: list[Row]) -> list[Row]:
    """Upstream's rows plus any current row whose code upstream no longer lists.

    Felicity sometimes replaces a model's product code (FLA48500: 0726048500 became
    0796048500), but batteries already sold keep their serial. Dropping the old code would
    rename those batteries and remove their rated sensors, history included.
    """
    codes = {row[2] for row in upstream}
    return sorted(upstream + [row for row in current if row[2] not in codes])


def render(version: str, rows: list[Row]) -> str:
    """The models.json text: one row per line, so catalog updates diff cleanly."""
    lines = ",\n".join(f"    {json.dumps(list(row), ensure_ascii=False)}" for row in rows)
    return f'{{\n  "catalog_version": {json.dumps(version)},\n  "models": [\n{lines}\n  ]\n}}\n'


def summarize(old: list[Row], new: list[Row]) -> str:
    """Markdown list of the models added and changed between two catalogs.

    Codes missing from ``new`` aren't listed: they're kept, so nothing is removed, and
    listing them would repeat every retired code in every later pull request.
    """
    old_by_code = {row[2]: row for row in old}
    new_by_code = {row[2]: row for row in new}

    def line(row: Row) -> str:
        energy = f", {row[5]} kWh" if row[5] is not None else ""
        return f"- `{row[2]}` {row[3]} (Type {row[0]} / SubType {row[1]}, {row[4]} Ah{energy})"

    sections = []
    for title, rows in (
        ("Added", [r for c, r in new_by_code.items() if c not in old_by_code]),
        (
            "Changed",
            [r for c, r in new_by_code.items() if c in old_by_code and old_by_code[c] != r],
        ),
    ):
        if rows:
            sections.append(f"### {title}\n\n" + "\n".join(line(r) for r in rows))
    return "\n\n".join(sections) + "\n" if sections else "No model changes.\n"


def _read_rows(path: Path) -> list[Row]:
    if not path.exists():
        return []
    return [tuple(row) for row in json.loads(path.read_text(encoding="utf-8"))["models"]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if models.json is stale")
    parser.add_argument("--summary", type=Path, help="write a Markdown change summary here")
    parser.add_argument("--output", type=Path, default=OUTPUT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    catalog = fetch_catalog()
    rows = extract_models(catalog)
    if not rows:
        raise RuntimeError("The product package has no battery models; refusing to write it")
    current = _read_rows(args.output)
    if args.summary is not None:
        args.summary.write_text(summarize(current, rows), encoding="utf-8")
    rows = keep_removed(current, rows)

    # The catalog's version also moves when only other devices (inverters...) change; that
    # alone isn't worth an update, so the stored version is the last one batteries changed in.
    if rows == current:
        print(f"No battery model changes (catalog {catalog['packageVersion']})")
        return 0
    if args.check:
        print(f"{args.output} is out of date (catalog {catalog['packageVersion']})")
        return 1
    args.output.write_text(render(str(catalog["packageVersion"]), rows), encoding="utf-8")
    print(f"Wrote {len(rows)} models from catalog {catalog['packageVersion']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
