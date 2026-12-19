# Changelog

#4.1.2
- :star: Home Assistant add-on: the MQTT broker is read from the Supervisor
  (`services: mqtt`), so the Mosquitto broker app works with no MQTT option
  to fill in. `MQTT_HOST` set in the options still takes precedence
- :star: Home Assistant add-on: `watchdog` URL on `/health`, so the
  Watchdog also restarts a stuck bridge; health is always on there
  (`HEALTH_ENABLED` / `HEALTH_PORT` options removed)
- :fire: `/health` now tolerates a Tydom or MQTT disconnection for 5 minutes
  (and the first 5 minutes after start, covering the button pairing) before
  reporting unhealthy: both reconnect on their own, a watchdog restart in
  the meantime only got in the way
- Docker image carries the `io.hass.type` and `io.hass.version` labels
- :fire: The Docker healthcheck now reads `HEALTH_ENABLED` and `HEALTH_PORT`
  from the Home Assistant add-on options too, not only from environment
  variables. With the health server disabled it reports healthy instead of
  leaving the container permanently "unhealthy" (add-on stuck in `startup`,
  and a watchdog restarting it in a loop)
- :fire: Keep retrying the MQTT broker at startup (5 s up to 1 min). A
  broker not ready yet, typically while Home Assistant starts, used to leave
  the bridge running without MQTT for good
- :fire: A command sent while the Tydom session is being re-established is
  dropped with a clear warning instead of failing with an unrelated error
- :lock: The alarm PIN is no longer written to the log when sending an alarm
  command fails
- :lock: The gateway password fetched from Delta Dore is no longer written to
  the log in DEBUG mode
- :fire: Numeric settings read from environment variables (`MQTT_PORT`, alarm
  zones, thermostat temperatures, ...) are now integers, not strings; an empty
  value falls back to the default
- :fire: Errors while parsing Tydom messages or updating sensors are logged
  with their traceback, and no longer swallow task cancellation
- Code cleanup: the whole code base passes Ruff's default rule set, now
  enforced in CI (module names excepted, kept for upstream compatibility)

#4.1.1
- :star: `TYDOM_PASSWORD` is back as an optional fallback, for hubs whose
  button never opens the pairing window (seen on a Tywell Pro, December 2026
  firmware). When set it takes precedence over the stored password; when
  empty, pairing with the button works as before

#4.1.0
- :fire: Keep local sessions alive: since the December 2026 firmware the hub
  closes a session after 60 s without an application request, so a
  `GET /ping` is now sent every 30 s in local mode
- :fire: Reconnect after any connection failure, with a growing delay (5 s up
  to 2 min). A TLS error on reconnection (`SSLEOFError`) used to kill the
  listening task silently: the process kept running but nothing reached Home
  Assistant any more
- :fire: The periodic refresh no longer stops for good after its first error
- :fire: The HTTP 401 handling (automatic re-pairing) works again with
  websockets >= 14
- :fire: The challenge request no longer blocks the event loop, and times out
- Empty `[]` answers from the hub are no longer logged as unknown messages
- Images are published on `ghcr.io/eoras/tydom2mqtt`

#4.0.0
- :boom: **Breaking**: `TYDOM_PASSWORD` is removed. In local mode the hub is
  paired at startup instead: press its button once when the logs ask for it,
  and the password is read and stored under `TYDOM_STATE_DIR` (`/data` by
  default). Upgrading therefore requires one button press, and a persistent
  volume on `/data` when running outside a Home Assistant add-on. Remote mode
  (no `TYDOM_IP`) now requires `DELTADORE_LOGIN` and `DELTADORE_PASSWORD`.
- :star: Add `tools/get_local_password.py` to read the hub's local password by
  hand, for inspection or recovery
- :fire: Fix local Digest authentication: the realm was hardcoded in lowercase
  while recent firmwares answer `Protected Area`, which made every local
  connection fail with HTTP 401 no matter the password
- :fire: A failed Delta Dore lookup no longer wipes the password and fails with
  a misleading "Tydom password must be defined"

# 3.6.0
- :star: Add support for garage door

# 3.5.3
- :fire: Fix Light command

# 3.5.2
- :fire: Fix HVAC actions on cooling mode

# 3.5.1
- :fire: Fix configuration not overrided when using HASS.io

# 3.5.0
- :star: Add HVAC switch mode

#3.4.8
- :fire: Fix garage door to allow setting a specific position

#3.4.7
- :star: Sensor name used in MQTT instead of "Mosquito"
- :fire: Fix doors missing sensors

#3.4.6
- Docker modifications

#3.4.5
- :star: Add automatic doors
- :fire: Fix errors on garage component

# 3.4.4 - FORK from fmartinou
- :star: add management of garage doors as a shutter and not a switch, also add garage_door_horizontal management
- :star: add management of Pack Tysense Outdoor

# 3.4.3
- :star: Add device polling 
- :star: Add HVAC cool mode
- :star: Automatically set HVAC action when setpoint > current temp

# 3.4.2
- :star: Add `PANIC` and `ACK` alarm commands
- :star: Add `state_class` to Home-Assistant energy sensors
- :fire: Fix `websocket is not defined` error
- :fire: Fix `syntax error` on light component

# 3.4.1
- :fire: Fix thermostat custom presets when not used

# 3.4.0
- :star: Add thermostat custom presets
- :fire: Fix uncaught exception at startup

# 3.3.1
- :fire: Fix HA 2023.8 mqtt entity naming convention warnings
- :fire: Fix Alarm attributes not updated

# 3.3.0
- :star: Add support for Radiator valves with thermostat
- :star: Home-Assistant sensors improvements (naming, ON/OFF value support...)
- :fire: Reconnect when connection to the Tydom is lost
- :fire: Fix update_sensors function bad filtering

# 3.2.0
- :star: Add `awning` devices
- :star: Add `other` devices

# 3.1.2
- :fire: Fix command parsing

# 3.1.1
- :fire: Fix startup error

# 3.1.0
- :star: Retrieve tydom credentials from Delta Dore cloud
- :fire: Enable SSL unsafe legacy renegotiation using ssl options instead of adding an openssl_conf.cnf file

# 3.0.2
- :star: Add `retain: true` to mqtt published message to avoid losing states when mqtt broker restarts

# 3.0.1
- :fire: Fix `'module' object is not callable` on several sensors

### 3.0.0
- :star: Add support for Smoke detectors (Tyxal DFR)
- :star: Add graceful shutdown
- :star: Add configuration validation
- :star: Cleanup code (wip)
- :fire: Make alarm pin code optional
- :fire: Mask sensitive configuration values in logs
- :fire: Fix log levels

### 2.6.6
- :fire: Fix regression because of Linux Alpine upgrade (`3.17` -> `3.16`)

### 2.6.5
- :fire: Revert the deletion of the AUTO boiler mode (`2.6.3`)

### 2.6.4
- :fire: Fix sensors for Kline sliding openings

### 2.6.3
- :fire: Replace hold_mode by preset_mode because of HA 2022.9 deprecation

### 2.6.2
- :fire: Fix unknown HA device classes

### 2.6.1
- :fire: Poll one device at a time to avoid sporadic Tybox DOS

### 2.6.0
- :star: Add support for TYPASS and Tywatt 5100 gaz sensor

### 2.5.0
- :star: Add sensor unknown for motion & door detectors
- :fire: Delete duplicate binary sensors
- :fire: Force value sensor to OFF/ON

### 2.4.0
- :star: Add support for Tywatt energy distribution (clamp)

### 2.3.1
- :fire: Fix cover config publication

### 2.3.0
- :star: Add cover tilt support
- :fire: Fix binary sensors created but not updated on HA

### 2.2.0
- :star: Add `Tywatt` support

### 2.1.0
- :star: Set Tydom IP and MAC as required
- :star: The Tydom Alarm PIN as optional.
- :star: Code massive rework (logger, statics, formatting...)
- :fire: Handle missing WWW-Authenticate header
- :fire: Fix alarm module
- :fire: Fix some logger bad calls

### 2.0.1
- :fire: Fix sensor type for windows giving status (OPEN, CLOSE, OPEN_HOPPER)
- :fire: Fix wrong binary_sensor type in some cases

### 2.0.0
- :star: Add boiler `AUTO` mode
- :star: Reduce Docker image size (`alpine` based)
- :star: Allow ability to run the image without `tty`
