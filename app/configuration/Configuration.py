import copy
import json
import logging
import os
import sys
import urllib.request
from dataclasses import dataclass

from configuration.PasswordStore import PasswordStore
from tydom.TydomClient import TydomClient

logger = logging.getLogger(__name__)

# Configuration constants
LOG_LEVEL = "LOG_LEVEL"
MQTT_HOST = "MQTT_HOST"
MQTT_PASSWORD = "MQTT_PASSWORD"
MQTT_PORT = "MQTT_PORT"
MQTT_SSL = "MQTT_SSL"
MQTT_USER = "MQTT_USER"
# Set by the Home Assistant Supervisor in every app container.
SUPERVISOR_TOKEN = "SUPERVISOR_TOKEN"
SUPERVISOR_MQTT_SERVICE_URL = "http://supervisor/services/mqtt"
TYDOM_ALARM_HOME_ZONE = "TYDOM_ALARM_HOME_ZONE"
TYDOM_ALARM_NIGHT_ZONE = "TYDOM_ALARM_NIGHT_ZONE"
TYDOM_ALARM_PIN = "TYDOM_ALARM_PIN"
TYDOM_IP = "TYDOM_IP"
TYDOM_MAC = "TYDOM_MAC"
TYDOM_PASSWORD = "TYDOM_PASSWORD"
TYDOM_POLLING_INTERVAL = "TYDOM_POLLING_INTERVAL"
TYDOM_STATE_DIR = "TYDOM_STATE_DIR"
TYDOM_PAIRING_TIMEOUT = "TYDOM_PAIRING_TIMEOUT"
DELTADORE_LOGIN = "DELTADORE_LOGIN"
DELTADORE_PASSWORD = "DELTADORE_PASSWORD"
THERMOSTAT_CUSTOM_PRESETS = "THERMOSTAT_CUSTOM_PRESETS"
THERMOSTAT_COOL_MODE_TEMP_DEFAULT = "THERMOSTAT_COOL_MODE_TEMP_DEFAULT"
THERMOSTAT_HEAT_MODE_TEMP_DEFAULT = "THERMOSTAT_HEAT_MODE_TEMP_DEFAULT"
HEALTH_ENABLED = "HEALTH_ENABLED"
HEALTH_PORT = "HEALTH_PORT"


@dataclass
class Configuration:
    log_level = str
    mqtt_host = str
    mqtt_password = str
    mqtt_port = int
    mqtt_ssl = bool
    mqtt_user = str
    tydom_alarm_home_zone = int
    tydom_alarm_night_zone = int
    tydom_alarm_pin = str
    tydom_ip = str
    tydom_mac = str
    tydom_password = str
    thermostat_custom_presets = list
    thermostat_cool_mode_temp_default = int
    thermostat_heat_mode_temp_default = int
    tydom_polling_interval = int
    health_enabled = bool
    health_port = int

    def __init__(self):
        self.log_level = os.getenv(LOG_LEVEL, "INFO").upper()
        self.mqtt_host = os.getenv(MQTT_HOST, "localhost")
        self.mqtt_password = os.getenv(MQTT_PASSWORD, None)
        self.mqtt_port = self._env_int(MQTT_PORT, 1883)
        self.mqtt_ssl = self._parse_bool(MQTT_SSL, os.getenv(MQTT_SSL, "false"), False)
        self.mqtt_user = os.getenv(MQTT_USER, None)
        # True once MQTT_HOST is set in the app options: the user's broker
        # then wins over the one Home Assistant provides.
        self.mqtt_host_from_options = False
        self.supervisor_token = os.getenv(SUPERVISOR_TOKEN)
        self.tydom_alarm_home_zone = self._env_int(TYDOM_ALARM_HOME_ZONE, 1)
        self.tydom_alarm_night_zone = self._env_int(TYDOM_ALARM_NIGHT_ZONE, 2)
        self.tydom_alarm_pin = os.getenv(TYDOM_ALARM_PIN, None)
        self.tydom_ip = os.getenv(TYDOM_IP, "mediation.tydom.com")
        self.tydom_mac = os.getenv(TYDOM_MAC, None)
        # Optional. Local mode normally pairs with the hub's button and remote
        # mode asks the Delta Dore cloud, but some hubs (e.g. Tywell Pro on
        # the December 2026 firmware) never open their pairing window: the
        # local password then has to be given by hand.
        self.tydom_password = os.getenv(TYDOM_PASSWORD, None)
        self.tydom_polling_interval = self._env_int(TYDOM_POLLING_INTERVAL, 300)
        self.tydom_state_dir = os.getenv(TYDOM_STATE_DIR, "/data")
        self.tydom_pairing_timeout = self._env_int(TYDOM_PAIRING_TIMEOUT, 180)
        self.password_store = PasswordStore(self.tydom_state_dir)
        self.deltadore_login = os.getenv(DELTADORE_LOGIN, None)
        self.deltadore_password = os.getenv(DELTADORE_PASSWORD, None)
        self.thermostat_custom_presets = os.getenv(THERMOSTAT_CUSTOM_PRESETS, None)
        self.thermostat_cool_mode_temp_default = self._env_int(
            THERMOSTAT_COOL_MODE_TEMP_DEFAULT, 26
        )
        self.thermostat_heat_mode_temp_default = self._env_int(
            THERMOSTAT_HEAT_MODE_TEMP_DEFAULT, 16
        )
        self.health_enabled = self._parse_bool(
            HEALTH_ENABLED, os.getenv(HEALTH_ENABLED, "true"), True
        )
        self.health_port = self._env_int(HEALTH_PORT, 8080)

    @staticmethod
    def load():
        configuration = Configuration()
        configuration.override_configuration_for_hassio()
        configuration.use_supervisor_mqtt_service()
        configuration.override_configuration_with_deltadore()
        configuration.resolve_local_password()
        configuration.validate()
        return configuration

    def is_local_mode(self):
        return self.tydom_ip != "mediation.tydom.com"

    def resolve_local_password(self):
        """Reuse the local password kept from a previous pairing, if any.

        A password set in TYDOM_PASSWORD always wins over the stored one.
        When neither exists the password stays empty and the client pairs
        with the hub's button at startup.
        """
        if not self.is_local_mode():
            return

        if self.tydom_password:
            logger.info("Using the Tydom local password from TYDOM_PASSWORD")
            return

        stored = self.password_store.read()
        if stored is not None:
            self.tydom_password = stored

    def override_configuration_for_hassio(self):
        hassio_options_file_path = "/data/options.json"
        try:
            with open(hassio_options_file_path) as f:
                logger.info(
                    "Hassio environment detected: loading configuration from /data/options.json"
                )
                try:
                    data = json.load(f)
                    logger.debug("Hassio configuration parsed (%s)", data)

                    if LOG_LEVEL in data and data[LOG_LEVEL] != "":
                        self.log_level = data[LOG_LEVEL].upper()

                    if TYDOM_MAC in data and data[TYDOM_MAC] != "":
                        self.tydom_mac = data[TYDOM_MAC]

                    if TYDOM_IP in data and data[TYDOM_IP] != "":
                        self.tydom_ip = data[TYDOM_IP]

                    if TYDOM_PASSWORD in data and data[TYDOM_PASSWORD] != "":
                        self.tydom_password = data[TYDOM_PASSWORD]

                    if (
                        TYDOM_POLLING_INTERVAL in data
                        and data[TYDOM_POLLING_INTERVAL] != ""
                    ):
                        self.tydom_polling_interval = int(data[TYDOM_POLLING_INTERVAL])

                    if (
                        TYDOM_PAIRING_TIMEOUT in data
                        and data[TYDOM_PAIRING_TIMEOUT] != ""
                    ):
                        self.tydom_pairing_timeout = int(data[TYDOM_PAIRING_TIMEOUT])

                    if DELTADORE_LOGIN in data and data[DELTADORE_LOGIN] != "":
                        self.deltadore_login = data[DELTADORE_LOGIN]

                    if DELTADORE_PASSWORD in data and data[DELTADORE_PASSWORD] != "":
                        self.deltadore_password = data[DELTADORE_PASSWORD]

                    if TYDOM_ALARM_PIN in data and data[TYDOM_ALARM_PIN] != "":
                        self.tydom_alarm_pin = str(data[TYDOM_ALARM_PIN])

                    if (
                        TYDOM_ALARM_HOME_ZONE in data
                        and data[TYDOM_ALARM_HOME_ZONE] != ""
                    ):
                        self.tydom_alarm_home_zone = data[TYDOM_ALARM_HOME_ZONE]

                    if (
                        TYDOM_ALARM_NIGHT_ZONE in data
                        and data[TYDOM_ALARM_NIGHT_ZONE] != ""
                    ):
                        self.tydom_alarm_night_zone = data[TYDOM_ALARM_NIGHT_ZONE]

                    if (
                        THERMOSTAT_COOL_MODE_TEMP_DEFAULT in data
                        and data[THERMOSTAT_COOL_MODE_TEMP_DEFAULT] != ""
                    ):
                        self.thermostat_cool_mode_temp_default = data[
                            THERMOSTAT_COOL_MODE_TEMP_DEFAULT
                        ]

                    if (
                        THERMOSTAT_HEAT_MODE_TEMP_DEFAULT in data
                        and data[THERMOSTAT_HEAT_MODE_TEMP_DEFAULT] != ""
                    ):
                        self.thermostat_heat_mode_temp_default = data[
                            THERMOSTAT_HEAT_MODE_TEMP_DEFAULT
                        ]

                    if MQTT_HOST in data and data[MQTT_HOST] != "":
                        self.mqtt_host = data[MQTT_HOST]
                        self.mqtt_host_from_options = True

                    if MQTT_USER in data and data[MQTT_USER] != "":
                        self.mqtt_user = data[MQTT_USER]

                    if MQTT_PASSWORD in data and data[MQTT_PASSWORD] != "":
                        self.mqtt_password = data[MQTT_PASSWORD]

                    if MQTT_PORT in data and data[MQTT_PORT] != "":
                        self.mqtt_port = data[MQTT_PORT]

                    if MQTT_SSL in data and data[MQTT_SSL] != "":
                        self.mqtt_ssl = self._parse_bool(
                            MQTT_SSL, data[MQTT_SSL], self.mqtt_ssl
                        )

                    if HEALTH_ENABLED in data and data[HEALTH_ENABLED] != "":
                        self.health_enabled = self._parse_bool(
                            HEALTH_ENABLED, data[HEALTH_ENABLED], self.health_enabled
                        )

                    if HEALTH_PORT in data and data[HEALTH_PORT] != "":
                        self.health_port = int(data[HEALTH_PORT])

                except Exception:
                    logger.exception("Parsing error in %s", hassio_options_file_path)

        except FileNotFoundError:
            logger.debug("Hassio environment not detected")

    def use_supervisor_mqtt_service(self):
        """Use the MQTT broker Home Assistant provides (``services: mqtt``).

        Inside Home Assistant the Supervisor hands out the broker's address
        and credentials (Mosquitto app), so nothing has to be typed in. A
        broker set by hand in the app options (MQTT_HOST) always wins.
        """
        if not self.supervisor_token or self.mqtt_host_from_options:
            return

        request = urllib.request.Request(
            SUPERVISOR_MQTT_SERVICE_URL,
            headers={"X-Supervisor-Token": self.supervisor_token},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                service = json.load(response)["data"]
            host = service["host"]
            port = int(service["port"])
        except (OSError, ValueError, KeyError, TypeError) as e:
            # 400 "Service not enabled": no MQTT broker app is installed.
            logger.warning(
                "No MQTT broker provided by Home Assistant (%s): install the "
                "Mosquitto broker app, or set MQTT_HOST in the options",
                e,
            )
            return

        self.mqtt_host = host
        self.mqtt_port = port
        self.mqtt_user = service.get("username") or None
        self.mqtt_password = service.get("password") or None
        self.mqtt_ssl = bool(service.get("ssl", False))
        logger.info(
            "Using the MQTT broker provided by Home Assistant (%s:%s)", host, port
        )

    def override_configuration_with_deltadore(self):
        if self.deltadore_login is None or self.deltadore_login == "":
            return
        if self.deltadore_password is None or self.deltadore_password == "":
            return

        if self.is_local_mode():
            # The cloud hands out the gateway's *remote* password, which a
            # local hub rejects. Local mode pairs with the hub instead.
            logger.warning(
                "Delta Dore cloud credentials are set but TYDOM_IP points at "
                "a local gateway (%s). The cloud password is a different "
                "secret and does not authenticate locally, so it is ignored: "
                "the hub's button is used to pair instead.",
                self.tydom_ip,
            )
            return

        tydom_password = TydomClient.getTydomCredentials(
            self.deltadore_login, self.deltadore_password, self.tydom_mac
        )

        if tydom_password is None or tydom_password == "":
            # Losing a perfectly good password because the cloud lookup failed
            # would fail validation later with a misleading message.
            logger.warning(
                "Could not retrieve the gateway password from Delta Dore. "
                "Keeping the configured password, if any."
            )
            return

        self.tydom_password = tydom_password

    def validate(self):
        configuration_to_print = copy.copy(self)

        # Mask sensitive values before logging
        configuration_to_print.tydom_password = Configuration.mask_value(
            configuration_to_print.tydom_password
        )
        configuration_to_print.mqtt_password = Configuration.mask_value(
            configuration_to_print.mqtt_password
        )
        configuration_to_print.deltadore_password = Configuration.mask_value(
            configuration_to_print.deltadore_password
        )
        configuration_to_print.tydom_alarm_pin = Configuration.mask_value(
            configuration_to_print.tydom_alarm_pin
        )
        configuration_to_print.supervisor_token = Configuration.mask_value(
            configuration_to_print.supervisor_token
        )

        logger.info("Validating configuration (%s", configuration_to_print.to_json())

        if self.tydom_mac is None or self.tydom_mac == "":
            logger.error("Tydom MAC address must be defined")
            sys.exit(1)

        if self.tydom_password is None or self.tydom_password == "":
            if self.is_local_mode():
                # A local hub gives out its own password once its button is
                # pressed, so this is a normal first-run state, not an error.
                logger.info(
                    "No stored password yet; will pair with the local hub at "
                    "startup (its button will have to be pressed once). If "
                    "the button does not work on your hub, set "
                    "TYDOM_PASSWORD to its local password instead."
                )
            else:
                logger.error(
                    "No password available for %s. Remote mode gets it from "
                    "your Delta Dore account, so DELTADORE_LOGIN and "
                    "DELTADORE_PASSWORD must be set. To connect locally "
                    "instead, set TYDOM_IP to the hub address on your LAN and "
                    "pair with its button.",
                    self.tydom_ip,
                )
                sys.exit(1)

        logger.info("The configuration is valid")

    def to_json(self):
        return json.dumps(self, default=lambda o: o.__dict__, sort_keys=True, indent=4)

    @staticmethod
    def _env_int(name, default):
        """Read an integer setting from the environment.

        Environment variables are always strings: returning them as-is gave
        some settings (MQTT_PORT, alarm zones, thermostat temperatures) a str
        where an int is expected. An unset or empty variable means default.
        """
        value = os.getenv(name)
        if value is None or value.strip() == "":
            return default
        try:
            return int(value)
        except ValueError:
            logger.error("%s must be an integer, got %r", name, value)
            sys.exit(1)

    @staticmethod
    def _parse_bool(name, value, default):
        """Parse a configuration value into a bool.

        Accepts the same truthy/falsy tokens for every boolean setting so the
        env-var and Hass.io paths behave identically. An unrecognized, non-empty
        value is not silently coerced: it is logged and falls back to ``default``
        so a typo (e.g. ``MQTT_SSL=ture``) is debuggable instead of quietly
        disabling the feature.
        """
        normalized = str(value).strip().lower()
        if normalized in ("true", "1", "yes"):
            return True
        if normalized in ("false", "0", "no", ""):
            return False
        logger.warning(
            "Unrecognized boolean value for %s: %r; defaulting to %s",
            name,
            value,
            default,
        )
        return default

    @staticmethod
    def mask_value(value, nb=1, char="*"):
        if value is None or value == "":
            return ""

        if len(value) < 2 * nb:
            return char * len(value)

        return f"{value[0:nb]}{char * (max(0, len(value) - (nb * 2)))}{value[len(value) - nb : len(value)]}"
