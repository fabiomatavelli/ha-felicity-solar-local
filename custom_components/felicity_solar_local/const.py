"""Constants for the Felicity Solar Local integration."""

DOMAIN = "felicity_solar_local"

# Where users request support for a battery model the integration doesn't recognize - see
# coordinator.py's unrecognized-model repair issue (scripts/probe.py mirrors this URL, since
# it can't import the integration).
NEW_ISSUE_URL = "https://github.com/fabiomatavelli/ha-felicity-solar-local/issues/new"

# Where inverter owners are pointed instead (see profiles.is_inverter_payload()): a separate
# community integration focused on Felicity inverters.
INVERTER_INTEGRATION_URL = "https://github.com/partach/ha_felicity"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_PERSISTENT_CONNECTION = "persistent_connection"
CONF_ENABLE_RAW_DATA_SENSOR = "enable_raw_data_sensor"
CONF_INVERT_CURRENT_SIGN = "invert_current_sign"

DEFAULT_PORT = 53970
DEFAULT_UPDATE_INTERVAL = 5
DEFAULT_PERSISTENT_CONNECTION = True
# Off by default: the raw-data sensor's extra_state_attributes embeds the entire device
# payload on every update, which at the fast default poll interval adds meaningful
# recorder/frontend overhead most users don't need day-to-day.
DEFAULT_ENABLE_RAW_DATA_SENSOR = False
# On by default: the battery reports current/power with the opposite sign of Home
# Assistant's convention (negative while charging, positive while discharging) - see
# coordinator.py's _invert_current_sign.
DEFAULT_INVERT_CURRENT_SIGN = True

# Floor when reconnecting every poll (persistent connection disabled) - keeps connection
# churn against the battery's embedded TCP stack reasonable.
MIN_UPDATE_INTERVAL = 10
# Floor when the connection is kept open across polls - skipping the reconnect overhead
# makes much faster polling safe.
MIN_UPDATE_INTERVAL_PERSISTENT = 5

DEFAULT_TIMEOUT = 5.0
# Best-effort timeout for flushing stray trailing bytes before reusing an open connection.
STRAY_BYTES_FLUSH_TIMEOUT = 0.05

# OS-level TCP keepalive tuning applied to persistent connections only (see api.py's
# _enable_keepalive). One-shot mode reconnects every poll, so there's no idle socket to
# probe. Not every platform supports every knob - these are best-effort tightening, not
# hard requirements.
TCP_KEEPALIVE_IDLE = 10  # seconds idle before the first probe
TCP_KEEPALIVE_INTERVAL = 5  # seconds between probes
TCP_KEEPALIVE_COUNT = 3  # probes before the OS considers the connection dead

QUERY_COMMAND = b"wifilocalMonitor:get dev real infor"
# Separate command returning {"dateTime": "<YYYYMMDDHHMMSS>", "timeZMin": <utc offset in
# minutes>, "rssi": <WiFi signal in dBm>, ...} - the main query's own "date" field carries no
# timezone, so this is how the device's UTC offset is learned. Confirmed live: both
# batteries returned timeZMin=60 (UTC+1).
DATE_QUERY_COMMAND = b"wifilocalMonitor:get Date"
# Neither value needs every poll, and a battery that doesn't answer costs a timeout each time.
DATE_QUERY_INTERVAL = 300.0  # seconds
# Separate command returning the device's model codes and firmware/hardware versions, e.g.
# {"version": "2.10", "Type": 112, "SubType": 7353, "M1SwVer": 203, "M2SwVer": 8, ...}.
# Versions don't change between polls, so like the date query it's queried once.
BASIC_INFO_QUERY_COMMAND = b"wifilocalMonitor:get dev basice infor"
ACK_BYTE = b"."
