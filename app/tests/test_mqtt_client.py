import asyncio

import pytest

from mqtt import MqttClient as mqtt_module
from mqtt.MqttClient import MqttClient


@pytest.fixture(autouse=True)
def _no_delay(monkeypatch):
    monkeypatch.setattr(mqtt_module, "MQTT_RECONNECT_DELAY_MIN", 0)
    monkeypatch.setattr(mqtt_module, "MQTT_RECONNECT_DELAY_MAX", 0)


def test_first_connection_is_retried_until_the_broker_answers(monkeypatch, caplog):
    """A broker not ready at startup used to leave the bridge without MQTT."""
    client = MqttClient(broker_host="core-mosquitto")
    attempts = []
    connected = object()

    async def open_client():
        attempts.append(1)
        if len(attempts) < 3:
            raise ConnectionRefusedError("broker not ready")
        return connected

    monkeypatch.setattr(client, "open_client", open_client)

    assert asyncio.run(client.connect()) is connected
    assert client.mqtt_client is connected
    assert len(attempts) == 3
    assert caplog.text.count("retrying") == 2


def test_cancellation_stops_the_retries(monkeypatch):
    client = MqttClient()

    async def open_client():
        raise asyncio.CancelledError

    monkeypatch.setattr(client, "open_client", open_client)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(client.connect())
