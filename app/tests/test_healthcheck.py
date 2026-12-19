import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import mock_open

import pytest

import healthcheck


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("HEALTH_ENABLED", raising=False)
    monkeypatch.delenv("HEALTH_PORT", raising=False)


def serve(status):
    """Start a local /health endpoint answering `status`; return its port."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_health_disabled_by_env_reports_healthy(monkeypatch):
    monkeypatch.setenv("HEALTH_ENABLED", "false")
    assert healthcheck.main() == 0


def test_health_disabled_in_addon_options_reports_healthy(monkeypatch):
    """The Home Assistant case: the option lives in /data/options.json."""
    payload = json.dumps({"HEALTH_ENABLED": False})
    monkeypatch.setattr("builtins.open", mock_open(read_data=payload))
    assert healthcheck.resolve_health_settings()[0] is False
    assert healthcheck.main() == 0


def test_health_port_from_addon_options(monkeypatch):
    payload = json.dumps({"HEALTH_PORT": 8099})
    monkeypatch.setattr("builtins.open", mock_open(read_data=payload))
    assert healthcheck.resolve_health_settings() == (True, 8099)


@pytest.mark.parametrize("status,expected", [(200, 0), (503, 1)])
def test_check_follows_the_endpoint_status(status, expected):
    server = serve(status)
    try:
        assert healthcheck.check(server.server_address[1]) == expected
    finally:
        server.shutdown()


def test_check_reports_unhealthy_when_nothing_listens():
    server = serve(200)
    port = server.server_address[1]
    server.shutdown()
    server.server_close()
    assert healthcheck.check(port) == 1
