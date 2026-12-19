#!/usr/bin/env python3
"""Docker healthcheck script for tydom2mqtt.

Docker runs this every 30 s (see the Dockerfile HEALTHCHECK). Exit code 0
means healthy, 1 unhealthy.
"""

import http.client
import logging
import os
import sys

# Run from any directory: the application packages live next to this file.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configuration.Configuration import Configuration

# Configuration logs at INFO while loading; keep the healthcheck output clean.
logging.disable(logging.INFO)


def resolve_health_settings():
    """Return (enabled, port) the way the application itself resolves them.

    Reading the environment alone missed the Home Assistant add-on options
    (/data/options.json), so HEALTH_ENABLED and HEALTH_PORT set from the add-on
    UI were ignored here while the application honoured them.
    """
    configuration = Configuration()
    configuration.override_configuration_for_hassio()
    return configuration.health_enabled, int(configuration.health_port)


def check(port):
    """Return 0 when the health endpoint answers 200, 1 otherwise."""
    try:
        # The health server listens on 0.0.0.0 (IPv4 only): aim at it directly
        # instead of "localhost", which may resolve to ::1 first.
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/health")
        response = conn.getresponse()
        conn.close()
        return 0 if response.status == 200 else 1
    except Exception:  # noqa: BLE001 - any failure to reach it means unhealthy
        return 1


def main():
    enabled, port = resolve_health_settings()
    if not enabled:
        # No health server is running, so there is nothing to judge: report
        # healthy rather than leaving the container permanently "unhealthy",
        # which keeps a Home Assistant add-on stuck in "startup" and can make
        # its watchdog restart it in a loop.
        return 0
    return check(port)


if __name__ == "__main__":
    sys.exit(main())
