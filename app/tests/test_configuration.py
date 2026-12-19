import json
import logging
from unittest.mock import mock_open

import pytest

from configuration.Configuration import Configuration


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    # Keep boolean settings under test isolated from the ambient environment.
    monkeypatch.delenv("MQTT_SSL", raising=False)
    monkeypatch.delenv("HEALTH_ENABLED", raising=False)
    monkeypatch.delenv("TYDOM_PASSWORD", raising=False)
    monkeypatch.delenv("MQTT_PORT", raising=False)
    monkeypatch.delenv("TYDOM_ALARM_HOME_ZONE", raising=False)
    monkeypatch.delenv("THERMOSTAT_HEAT_MODE_TEMP_DEFAULT", raising=False)


# Regression guard for the gmqtt `'str' object has no attribute 'wrap_bio'`
# crash: MQTT_SSL must resolve to a real bool, never a truthy string.
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("true", True),
        ("True", True),
        ("1", True),
        ("yes", True),
        ("false", False),
        ("FALSE", False),
        ("0", False),
        ("no", False),
        ("", False),
        ("garbage", False),
    ],
)
def test_mqtt_ssl_parsed_to_bool(monkeypatch, raw, expected):
    monkeypatch.setenv("MQTT_SSL", raw)
    cfg = Configuration()
    # `is` rather than `==`: the whole point of the fix is a real bool.
    assert cfg.mqtt_ssl is expected


def test_mqtt_ssl_unset_defaults_false():
    cfg = Configuration()
    assert cfg.mqtt_ssl is False


def test_health_enabled_unset_defaults_true():
    cfg = Configuration()
    assert cfg.health_enabled is True


def test_unrecognized_mqtt_ssl_warns(monkeypatch, caplog):
    monkeypatch.setenv("MQTT_SSL", "enable")
    with caplog.at_level(logging.WARNING):
        cfg = Configuration()
    assert cfg.mqtt_ssl is False
    assert any(
        "MQTT_SSL" in record.message and record.levelno == logging.WARNING
        for record in caplog.records
    )


@pytest.mark.parametrize(
    "ssl_value,expected",
    [
        (False, False),
        (True, True),
        ("false", False),
        ("true", True),
    ],
)
def test_hassio_mqtt_ssl_parsed_to_bool(monkeypatch, ssl_value, expected):
    payload = json.dumps(
        {"TYDOM_MAC": "001A25", "TYDOM_PASSWORD": "secret", "MQTT_SSL": ssl_value}
    )
    cfg = Configuration()  # constructor does no file I/O
    # Patch open only for the override so the Hass.io options file is faked.
    monkeypatch.setattr("builtins.open", mock_open(read_data=payload))
    cfg.override_configuration_for_hassio()
    assert cfg.mqtt_ssl is expected


# TYDOM_PASSWORD is the fallback for hubs whose button never opens a pairing
# window (seen on a Tywell Pro, December 2026 firmware).
def make_local(monkeypatch, tmp_path, env_password=None):
    monkeypatch.setenv("TYDOM_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("TYDOM_IP", "192.168.1.20")
    if env_password is not None:
        monkeypatch.setenv("TYDOM_PASSWORD", env_password)
    return Configuration()


def test_tydom_password_env_wins_over_stored(monkeypatch, tmp_path):
    configuration = make_local(monkeypatch, tmp_path, env_password="typed")
    configuration.password_store.write("stored")
    configuration.resolve_local_password()
    assert configuration.tydom_password == "typed"


def test_stored_password_used_when_tydom_password_unset(monkeypatch, tmp_path):
    configuration = make_local(monkeypatch, tmp_path)
    configuration.password_store.write("stored")
    configuration.resolve_local_password()
    assert configuration.tydom_password == "stored"


def test_no_password_leaves_pairing_to_the_button(monkeypatch, tmp_path):
    configuration = make_local(monkeypatch, tmp_path)
    configuration.resolve_local_password()
    assert not configuration.tydom_password


def test_hassio_tydom_password_option(monkeypatch, tmp_path):
    configuration = make_local(monkeypatch, tmp_path)
    payload = json.dumps({"TYDOM_PASSWORD": "typed"})
    monkeypatch.setattr("builtins.open", mock_open(read_data=payload))
    configuration.override_configuration_for_hassio()
    assert configuration.tydom_password == "typed"


def test_hassio_empty_tydom_password_is_ignored(monkeypatch, tmp_path):
    configuration = make_local(monkeypatch, tmp_path)
    payload = json.dumps({"TYDOM_PASSWORD": ""})
    monkeypatch.setattr("builtins.open", mock_open(read_data=payload))
    configuration.override_configuration_for_hassio()
    assert not configuration.tydom_password


def test_numeric_env_settings_are_ints(monkeypatch):
    monkeypatch.setenv("MQTT_PORT", "1884")
    monkeypatch.setenv("TYDOM_ALARM_HOME_ZONE", "3")
    monkeypatch.setenv("THERMOSTAT_HEAT_MODE_TEMP_DEFAULT", "18")
    configuration = Configuration()
    assert configuration.mqtt_port == 1884
    assert configuration.tydom_alarm_home_zone == 3
    assert configuration.thermostat_heat_mode_temp_default == 18


def test_empty_numeric_env_setting_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("MQTT_PORT", "")
    assert Configuration().mqtt_port == 1883


def test_invalid_numeric_env_setting_exits(monkeypatch):
    monkeypatch.setenv("MQTT_PORT", "abc")
    with pytest.raises(SystemExit):
        Configuration()
