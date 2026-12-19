import asyncio
import logging
import ssl

import pytest
import websockets
from websockets.http11 import Response

from tydom import TydomClient as tydom_module
from tydom.MessageHandler import MessageHandler
from tydom.TydomClient import TydomClient, TydomConnectionError

MAC = "001A25123456"


def make_client(host="192.168.1.20", password="secret"):
    return TydomClient(
        mac=MAC,
        password=password,
        polling_interval=300,
        thermostat_cool_mode_temp_default=26,
        thermostat_heat_mode_temp_default=19,
        host=host,
    )


# --- digest challenge -------------------------------------------------------


def test_parse_digest_challenge_keeps_the_realm_case_and_opaque():
    challenge = TydomClient.parse_digest_challenge(
        'Digest realm="Protected Area", qop="auth", nonce="abc", opaque="xyz"'
    )
    assert challenge == {
        "realm": "Protected Area",
        "qop": "auth",
        "nonce": "abc",
        "opaque": "xyz",
    }


def test_parse_digest_challenge_by_name_not_position():
    challenge = TydomClient.parse_digest_challenge(
        'Digest nonce=abc, qop=auth, realm="Protected Area"'
    )
    assert challenge["nonce"] == "abc"
    assert challenge["realm"] == "Protected Area"


def test_build_digest_headers_echoes_realm_and_opaque():
    client = make_client()
    header = client.build_digest_headers(
        {"realm": "Protected Area", "nonce": "abc", "qop": "auth", "opaque": "xyz"}
    )
    assert 'realm="Protected Area"' in header
    assert 'opaque="xyz"' in header
    assert f'username="{MAC}"' in header


# --- connection errors are retryable, not fatal ----------------------------


def test_tls_eof_during_challenge_raises_a_retryable_error(monkeypatch):
    """The 2026-12 outage: SSLEOFError used to kill listen_tydom silently."""
    client = make_client()

    def refuse_tls():
        raise ssl.SSLEOFError(8, "EOF occurred in violation of protocol")

    monkeypatch.setattr(client, "fetch_challenge", refuse_tls)

    with pytest.raises(TydomConnectionError):
        asyncio.run(client.connect())


def test_hub_hanging_up_during_upgrade_raises_a_retryable_error(monkeypatch):
    client = make_client()
    monkeypatch.setattr(
        client,
        "fetch_challenge",
        lambda: 'Digest realm="Protected Area", qop="auth", nonce="abc"',
    )

    async def hang_up(*args, **kwargs):
        raise websockets.exceptions.InvalidMessage("did not receive a valid HTTP")

    monkeypatch.setattr(tydom_module.websockets, "connect", hang_up)

    with pytest.raises(TydomConnectionError, match="most likely rejected"):
        asyncio.run(client.connect())


def test_non_401_status_raises_a_retryable_error(monkeypatch):
    client = make_client()
    monkeypatch.setattr(client, "fetch_challenge", lambda: None)

    async def refuse(*args, **kwargs):
        raise websockets.exceptions.InvalidStatus(Response(503, "busy", {}))

    monkeypatch.setattr(tydom_module.websockets, "connect", refuse)

    with pytest.raises(TydomConnectionError, match="HTTP 503"):
        asyncio.run(client.connect())


# --- local keep-alive -------------------------------------------------------


class FakeConnection:
    def __init__(self):
        self.sent = []
        self.closed = False

    async def send(self, data):
        self.sent.append(data)

    async def close(self):
        self.closed = True


def test_local_session_sends_application_pings(monkeypatch):
    monkeypatch.setattr(tydom_module, "LOCAL_KEEPALIVE_INTERVAL", 0.01)
    client = make_client()

    async def scenario():
        client.connection = FakeConnection()
        client.start_keepalive()
        await asyncio.sleep(0.05)
        sent = list(client.connection.sent)
        await client.disconnect()
        return sent

    sent = asyncio.run(scenario())
    assert len(sent) >= 2
    assert all(message.startswith(b"GET /ping HTTP/1.1") for message in sent)


def test_disconnect_stops_the_keepalive(monkeypatch):
    monkeypatch.setattr(tydom_module, "LOCAL_KEEPALIVE_INTERVAL", 0.01)
    client = make_client()

    async def scenario():
        connection = FakeConnection()
        client.connection = connection
        client.start_keepalive()
        task = client.keepalive_task
        await client.disconnect()
        await asyncio.sleep(0.03)
        return connection, task

    connection, task = asyncio.run(scenario())
    assert connection.closed
    assert task.cancelled() or task.done()
    assert client.connection is None
    assert client.keepalive_task is None


def test_remote_session_has_no_application_keepalive():
    client = make_client(host="mediation.tydom.com")

    async def scenario():
        client.connection = FakeConnection()
        client.start_keepalive()
        return client.keepalive_task

    assert asyncio.run(scenario()) is None


# --- message handling -------------------------------------------------------


@pytest.mark.parametrize("payload", ["[]", "[]\r\n", "{}"])
def test_empty_json_is_ignored_without_warning(payload, caplog):
    handler = MessageHandler(
        incoming_bytes=b"", tydom_client=make_client(), mqtt_client=None
    )
    asyncio.run(handler.parse_response(payload))
    assert "Unknown message type" not in caplog.text


# --- commands while the session is down -------------------------------------


class ClosedConnection(FakeConnection):
    async def send(self, data):
        raise websockets.ConnectionClosed(None, None)


def test_command_while_reconnecting_is_dropped_with_a_warning(caplog):
    client = make_client()
    client.connection = None
    result = asyncio.run(client.put_devices_data("1", "1", "position", "50"))
    assert result == 0
    assert "not connected" in caplog.text
    assert "command position for device 1 not sent" in caplog.text


def test_command_on_a_closed_connection_is_dropped_with_a_warning(caplog):
    client = make_client()
    client.connection = ClosedConnection()
    assert asyncio.run(client.send_bytes(b"x", "test request")) is False
    assert "connection closed: test request not sent" in caplog.text


def test_alarm_pin_never_reaches_the_logs(caplog):
    caplog.set_level(logging.DEBUG)
    client = make_client()
    client.alarm_pin = "246813"
    client.connection = FakeConnection()
    asyncio.run(client.put_alarm_cdata("1", "1", value="ON"))
    client.connection = None
    asyncio.run(client.put_alarm_cdata("1", "1", value="ON"))
    assert client.connection is None
    assert "246813" not in caplog.text
