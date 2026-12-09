"""Integration metadata invariants."""

import json
from pathlib import Path

from custom_components.electros_ev_charger.const import DOMAIN

INTEGRATION_PATH = (
    Path(__file__).parents[1] / "custom_components" / "electros_ev_charger"
)


def test_manifest_domain_matches_integration_package() -> None:
    manifest = json.loads((INTEGRATION_PATH / "manifest.json").read_text())

    assert DOMAIN == INTEGRATION_PATH.name
    assert manifest["domain"] == DOMAIN


def test_all_home_assistant_translation_files_are_valid_json() -> None:
    for translation in (INTEGRATION_PATH / "translations").glob("*.json"):
        json.loads(translation.read_text(encoding="utf-8"))
    json.loads((INTEGRATION_PATH / "strings.json").read_text(encoding="utf-8"))


def test_translations_cover_every_sensor_and_enum_state() -> None:
    from custom_components.electros_ev_charger.sensor import DESCRIPTIONS

    expected_sensors = {description.key for description in DESCRIPTIONS}
    expected_statuses = set(
        next(item for item in DESCRIPTIONS if item.key == "status").options or []
    )

    for language in ("en", "uk"):
        translations = json.loads(
            (INTEGRATION_PATH / "translations" / f"{language}.json").read_text(
                encoding="utf-8"
            )
        )
        sensors = translations["entity"]["sensor"]
        assert set(sensors) == expected_sensors
        assert all("name" in sensor for sensor in sensors.values())
        assert set(sensors["status"]["state"]) == expected_statuses
        assert set(translations["entity"]["switch"]) == {"charging_enabled"}
        assert translations["entity"]["switch"]["charging_enabled"]["name"]
        assert translations["device"]["charger"]["name"]


def test_local_brand_assets_have_home_assistant_sizes() -> None:
    import struct

    brand_path = INTEGRATION_PATH / "brand"
    for image_name, dimensions in (
        ("icon.png", (256, 256)),
        ("icon@2x.png", (512, 512)),
        ("logo.png", (512, 160)),
        ("logo@2x.png", (1024, 320)),
        ("dark_logo.png", (512, 160)),
        ("dark_logo@2x.png", (1024, 320)),
    ):
        image = (brand_path / image_name).read_bytes()
        assert image.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", image[16:24]) == dimensions
