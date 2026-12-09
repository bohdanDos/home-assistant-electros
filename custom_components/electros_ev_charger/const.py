"""Constants for ElectroS EV Charger."""

DOMAIN = "electros_ev_charger"
CONF_HOST = "host"
WEBSOCKET_PATH = "/ws"
CONNECT_TIMEOUT = 8
RECONNECT_DELAY = 5
ACK = "OK"
CHARGING_CURRENTS = tuple(range(32, 5, -2))
COMMAND_START = "start"
COMMAND_STOP = "stop"

STATUS_CODES = {
    0: "Waiting for vehicle",
    1: "Connected, not charging",
    2: "Charging",
    3: "Charging error",
    4: "Charging prohibited",
    5: "Input voltage too low",
    6: "Communication error",
    16: "Leakage detected",
    32: "Overcurrent",
    64: "Diode protection error",
}

STATUS_KEYS = {
    0: "waiting_for_vehicle",
    1: "connected_not_charging",
    2: "charging",
    3: "charging_error",
    4: "charging_prohibited",
    5: "input_voltage_too_low",
    6: "communication_error",
    16: "leakage_detected",
    32: "overcurrent",
    64: "diode_protection_error",
}
