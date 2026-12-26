import re

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo

DOMAIN = "radiacode_analysis"

CONF_ADDRESS = "address"
CONF_NAME = "name"

CONF_POLL_INTERVAL = "poll_interval"
DEFAULT_POLL_INTERVAL = 5
MIN_POLL_INTERVAL = 5
MAX_POLL_INTERVAL = 300

CONF_SPECTRUM_INTERVAL = "spectrum_interval"
DEFAULT_SPECTRUM_INTERVAL = 60
MAX_SPECTRUM_INTERVAL = 3600

CONF_ACKNOWLEDGED_WRITES = "acknowledged_writes"
DEFAULT_ACKNOWLEDGED_WRITES = False

SENSOR_DOSE_RATE        = "dose_rate"
SENSOR_COUNT_RATE       = "count_rate"
SENSOR_ACCUMULATED_DOSE = "accumulated_dose"
SENSOR_DOSE_COUNTER     = "dose_counter"
SENSOR_BATTERY          = "battery"
SENSOR_TEMPERATURE      = "temperature"
SENSOR_HARDNESS         = "hardness"

SWITCH_SOUND_ON     = "sound_on"
SWITCH_VIBRO_ON     = "vibro_on"
SWITCH_DISPLAY_ON   = "display_on"
SWITCH_BACKLIGHT_ON = "display_backlight_on"

SWITCH_BLE_CONNECTED = "ble_connected"

NUMBER_DISPLAY_BRIGHTNESS = "display_brightness"
NUMBER_DR_ALARM_L1        = "dr_alarm_level1"
NUMBER_DR_ALARM_L2        = "dr_alarm_level2"
NUMBER_DS_ALARM_L1        = "ds_alarm_level1"
NUMBER_DS_ALARM_L2        = "ds_alarm_level2"
NUMBER_CR_ALARM_L1        = "cr_alarm_level1"
NUMBER_CR_ALARM_L2        = "cr_alarm_level2"

SELECT_DISPLAY_DIRECTION = "display_direction"
SELECT_DISPLAY_OFF_TIME  = "display_off_time"

BUTTON_DOSE_RESET = "dose_reset"
BUTTON_SPECTRUM_RESET = "spectrum_reset"

SENSOR_SPECTRUM = "spectrum"

SERVICE_GET_SPECTRUM = "get_spectrum"
ATTR_ACCUMULATED = "accumulated"

SENSOR_RSSI = "rssi"

SENSOR_SIPM_BIAS   = "sipm_bias_mv"
SENSOR_MCU_TEMP    = "mcu_temperature"
SENSOR_MCU_VREF    = "mcu_vref_mv"

REMOVED_SENSOR_KEYS = ("acc_x", "acc_y", "acc_z")

SENSOR_RADIATION_ALARM = "radiation_alarm"
ALARM_STATE_NONE = "none"
ALARM_STATE_L1 = "l1"
ALARM_STATE_L2 = "l2"

BINARY_SENSOR_CONNECTIVITY = "connectivity"


def model_of(serial: str) -> str | None:
    m = re.match(r"(RC-\d+G?)", (serial or "").upper())
    return m.group(1) if m else None


def model_from_name(name: str) -> str:
    m = re.search(r"(?:RC|Radia ?Code)[-_ ]?(\d{3})(G?)", name or "", re.IGNORECASE)
    return f"RC-{m.group(1)}{m.group(2).upper()}" if m else "Radiacode"


def build_device_info(address: str, name: str) -> DeviceInfo:
    model = model_from_name(name)
    return DeviceInfo(
        identifiers={(DOMAIN, address)},
        connections={(CONNECTION_BLUETOOTH, address)},
        name=name,
        manufacturer="Radiacode",
        model=model,
    )


def find_device(hass, identifier: tuple[str, str], entry_id: str):
    registry = dr.async_get(hass)
    if hasattr(registry, "async_get_device_by_identifier"):
        return registry.async_get_device_by_identifier(identifier, entry_id)
    return registry.async_get_device(identifiers={identifier})
