import json

from scripts.test_live_matching import DEFAULT_SCAN_SETTINGS, load_scan_settings


def test_scan_settings_default_to_retries(tmp_path):
    settings = load_scan_settings(tmp_path)

    assert settings == DEFAULT_SCAN_SETTINGS


def test_scan_settings_load_overrides_and_clamp_values(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "scan.json").write_text(
        json.dumps({
            "retry_attempts": 99,
            "retry_base_delay_seconds": -1,
            "retry_max_delay_seconds": "not-a-number",
        }),
        encoding="utf-8",
    )

    settings = load_scan_settings(tmp_path)

    assert settings["retry_attempts"] == 6
    assert settings["retry_base_delay_seconds"] == 0.0
    assert settings["retry_max_delay_seconds"] == DEFAULT_SCAN_SETTINGS["retry_max_delay_seconds"]


def test_invalid_scan_config_json_is_ignored(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "scan.json").write_text("{not json", encoding="utf-8")

    assert load_scan_settings(tmp_path) == DEFAULT_SCAN_SETTINGS
