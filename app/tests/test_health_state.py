import importlib

import pytest

from health.HealthState import HealthState

# The package re-exports the class under the module's name: get the module.
health_state_module = importlib.import_module("health.HealthState")


@pytest.fixture
def clock(monkeypatch):
    now = {"t": 1000.0}
    monkeypatch.setattr(health_state_module.time, "time", lambda: now["t"])
    HealthState.reset()
    yield now
    HealthState.reset()


def connected_state():
    state = HealthState()
    state.update_mqtt_status(True)
    state.update_tydom_status(True)
    return state


def test_healthy_when_both_connected(clock):
    assert connected_state().is_healthy()


def test_short_tydom_outage_stays_healthy(clock):
    state = connected_state()
    state.update_tydom_status(False)
    clock["t"] += 299
    assert state.is_healthy()


def test_long_tydom_outage_is_unhealthy(clock):
    state = connected_state()
    state.update_tydom_status(False)
    clock["t"] += 301
    assert not state.is_healthy()


def test_long_mqtt_outage_is_unhealthy(clock):
    state = connected_state()
    state.update_mqtt_status(False)
    clock["t"] += 301
    assert not state.is_healthy()


def test_reconnecting_resets_the_grace_period(clock):
    state = connected_state()
    state.update_tydom_status(False)
    clock["t"] += 200
    state.update_tydom_status(True)
    state.update_tydom_status(False)
    clock["t"] += 200
    assert state.is_healthy()


def test_startup_gets_the_grace_period(clock):
    state = HealthState()
    clock["t"] += 200
    assert state.is_healthy()
    clock["t"] += 200
    assert not state.is_healthy()
