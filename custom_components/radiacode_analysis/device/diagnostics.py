from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from ..const import CONF_BFS_STATION, CONF_IMPORT_FOLDER, CONF_RAIN, CONF_SNOW
from .const import CONF_ADDRESS, CONF_NAME, DOMAIN
from .coordinator import RadiaCodeCoordinator
from .radiacode_ble.firmware_profiles import PROFILES

TO_REDACT = {
    CONF_ADDRESS,
    CONF_NAME,
    "serial",
    "source",
    "serial_number",
    "advertisement_source_at_connect",
    "connection_request_source",
    "connection_request_source_name",
    "connection_request_scanner_source",
    "active_connection_source",
    "active_connection_source_name",
    "active_connection_via",
    "best_alternative",
}

PRIVATE_OPTIONS = {CONF_BFS_STATION, CONF_IMPORT_FOLDER, CONF_RAIN, CONF_SNOW}
_CONFIGURATION_SOURCES = {"device", "storage", "firmware_profile"}
_PUBLIC_PROFILE_NAMES = {profile.name for profile in PROFILES}


def _redact_transport(status: dict[str, Any]) -> dict[str, Any]:
    redacted = async_redact_data(status, TO_REDACT)
    configuration = status.get("configuration")
    if isinstance(configuration, dict):
        source = configuration.get("source")
        if isinstance(source, str) and source in _CONFIGURATION_SOURCES:
            redacted["configuration"]["source"] = source
        profile = configuration.get("firmware_profile")
        if source == "firmware_profile" and isinstance(profile, dict):
            name = profile.get("name")
            if isinstance(name, str) and name in _PUBLIC_PROFILE_NAMES:
                redacted["configuration"]["firmware_profile"]["name"] = name
    return redacted


def _redact_runtime(status: dict[str, Any]) -> dict[str, Any]:
    redacted = async_redact_data(status, TO_REDACT | {"error"})
    maintenance = redacted["maintenance"]
    maintenance["errors"] = dict.fromkeys(maintenance["errors"], REDACTED)
    return redacted


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator: RadiaCodeCoordinator = hass.data[DOMAIN][entry.entry_id]
    data = coordinator.data
    sensors = asdict(data.sensors) if data is not None else None
    if sensors is not None:
        for key in ("measurement_time", "temperature_time", "accumulated_dose_time"):
            if sensors.get(key) is not None:
                sensors[key] = sensors[key].isoformat()

    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), PRIVATE_OPTIONS),
        },
        "device": {
            "serial_number": "**REDACTED**" if coordinator.serial_number else None,
            "firmware_version": coordinator.firmware_version,
            "sfr_register_directory": (
                coordinator.sfr_file.splitlines()
                if coordinator.sfr_file
                else None
            ),
        },
        "connection": {
            "monitoring_status": coordinator.monitoring_status,
            "last_sample_at": coordinator.last_sample_at,
            "ble_connected": coordinator.is_ble_connected,
            "user_disconnected": coordinator.user_disconnected,
            "connection_count": coordinator.connection_count,
            "last_error": REDACTED if coordinator.last_error else None,
            "last_poll_duration": coordinator.last_poll_duration,
            "last_update_success": coordinator.last_update_success,
        },
        "sensors": sensors,
        "settings": asdict(data.settings) if data is not None else None,
        "device_health": asdict(data.diagnostics) if data is not None else None,
        "spectrum": async_redact_data(coordinator.spectrum_status, {"last_error"}),
        "runtime": _redact_runtime(coordinator.runtime_status),
        "transport": _redact_transport(coordinator.transport_status),
    }
