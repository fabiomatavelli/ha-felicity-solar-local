"""Tests for the standalone scripts/update_models.py helper (no network)."""

from __future__ import annotations

import importlib.util
import io
import json
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "update_models.py"

CATALOG = {
    "packageVersion": "1.1.999",
    "productPackageDetailList": [
        {
            "typeCode": "112",
            "subTypeCode": "7300",
            "appTemplateKey": "BAT-0",
            "modelList": [
                {
                    "productCode": "0745048280",
                    "deviceModel": "FLA48280-EU",
                    "capacity": "280",
                    "ratedEnergy": 14.3,
                    "nameplateRatedPower": "7.5kW",
                },
                {
                    "productCode": "0726048300",
                    "deviceModel": "FLA48300",
                    "capacity": "300",
                    "ratedEnergy": None,
                },
                {"productCode": "0000000000", "deviceModel": "unknow", "capacity": "0"},
            ],
        },
        {
            "typeCode": "119",
            "subTypeCode": "0",
            "modelList": [
                {
                    "productCode": "0714600050",
                    "deviceModel": "BCU600050",
                    "capacity": "50",
                    "ratedEnergy": 30.72,
                },
            ],
        },
        {
            "typeCode": "80",
            "subTypeCode": "1",
            "modelList": [{"productCode": "0101", "deviceModel": "IVEM", "capacity": "1"}],
        },
    ],
}


@pytest.fixture(scope="module")
def script() -> ModuleType:
    # scripts/ isn't a package - load the file directly, the same way it's run.
    spec = importlib.util.spec_from_file_location("update_models", _SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def offline(script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Serve CATALOG through the script's HTTP helpers; returns the requests made."""
    calls: list[Any] = []
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("product_package_1.1.999.json", json.dumps(CATALOG))

    def post_json(url: str, body: dict[str, Any]) -> dict[str, Any]:
        calls.append((url, body))
        return {"code": 200, "data": {"packageVersion": "1.1.999", "fileUrl": "https://x/p.zip"}}

    def download(url: str) -> bytes:
        calls.append(url)
        return archive.getvalue()

    monkeypatch.setattr(script, "_post_json", post_json)
    monkeypatch.setattr(script, "_download", download)
    return calls


def test_extract_keeps_battery_models_with_a_capacity(script: ModuleType) -> None:
    assert script.extract_models(CATALOG) == [
        (112, 7300, "0726048300", "FLA48300", 300, None),
        (112, 7300, "0745048280", "FLA48280-EU", 280, 14.3),
        (119, 0, "0714600050", "BCU600050", 50, 30.72),
    ]


def test_main_writes_then_check_passes(
    script: ModuleType, offline: list[Any], tmp_path: Path
) -> None:
    output = tmp_path / "models.json"

    assert script.main(["--output", str(output)]) == 0
    written = json.loads(output.read_text())
    assert written["catalog_version"] == "1.1.999"
    assert len(written["models"]) == 3
    assert offline[0] == (script.PACKAGE_URL, {"id": "0"})
    # One row per line, so a catalog update diffs one line per model.
    assert '    [112, 7300, "0745048280", "FLA48280-EU", 280, 14.3],\n' in output.read_text()

    assert script.main(["--output", str(output), "--check"]) == 0


def test_check_fails_when_stale(script: ModuleType, offline: list[Any], tmp_path: Path) -> None:
    output = tmp_path / "models.json"
    output.write_text(script.render("1.1.1", [(112, 7300, "0726048300", "FLA48300", 300, None)]))

    assert script.main(["--output", str(output), "--check"]) == 1
    assert "1.1.1" in output.read_text()


def test_version_only_bump_leaves_the_file_alone(
    script: ModuleType, offline: list[Any], tmp_path: Path
) -> None:
    # A new catalog version that only touched other devices (e.g. inverters).
    output = tmp_path / "models.json"
    stale = script.render("1.1.1", script.extract_models(CATALOG))
    output.write_text(stale)

    assert script.main(["--output", str(output), "--check"]) == 0
    assert script.main(["--output", str(output)]) == 0
    assert output.read_text() == stale


def test_summary_lists_added_changed_and_removed(
    script: ModuleType, offline: list[Any], tmp_path: Path
) -> None:
    output = tmp_path / "models.json"
    summary = tmp_path / "summary.md"
    output.write_text(
        script.render(
            "1.1.1",
            [
                (112, 7300, "0726048300", "FLA48300", 250, None),
                (112, 7353, "0757048314", "FLB48314TG1-H", 314, 16.0),
            ],
        )
    )

    script.main(["--output", str(output), "--summary", str(summary)])
    text = summary.read_text()

    assert "### Added" in text
    assert "`0745048280` FLA48280-EU (Type 112 / SubType 7300, 280 Ah, 14.3 kWh)" in text
    assert "### Changed\n\n- `0726048300` FLA48300 (Type 112 / SubType 7300, 300 Ah)" in text
    assert "### Removed upstream (kept in models.json)\n\n- `0757048314` FLB48314TG1-H" in text
    # Batteries already sold keep their serial, so a code Felicity drops stays.
    codes = [row[2] for row in json.loads(output.read_text())["models"]]
    assert "0757048314" in codes


def test_bad_reply_raises(script: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(script, "_post_json", lambda url, body: {"code": 401, "data": None})

    with pytest.raises(RuntimeError, match="Unexpected product package reply"):
        script.fetch_catalog()


def test_removal_alone_changes_nothing(
    script: ModuleType, offline: list[Any], tmp_path: Path
) -> None:
    output = tmp_path / "models.json"
    retired = (112, 7500, "0726048500", "FLA48500", 500, None)
    before = script.render("1.1.1", sorted([*script.extract_models(CATALOG), retired]))
    output.write_text(before)

    assert script.main(["--output", str(output), "--check"]) == 0
    assert script.main(["--output", str(output)]) == 0
    assert output.read_text() == before
