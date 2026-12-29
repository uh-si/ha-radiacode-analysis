from __future__ import annotations

import re

import voluptuous as vol

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak, async_discovered_service_info
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector, EntitySelectorConfig, NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector,
)

from .bfs import KENN
from .const import (
    CONF_ADDRESS, CONF_BFS, CONF_BFS_STATION, CONF_IMPORT_FOLDER, CONF_INTERVAL, CONF_LIVE_WINDOW, CONF_NAME,
    CONF_RAIN, CONF_RETENTION, CONF_SNOW, DEFAULT_INTERVAL, DEFAULT_LIVE_WINDOW, DEFAULT_RETENTION, DOMAIN, NAME,
    NAME_DE,
)
from .device.const import (
    CONF_ACKNOWLEDGED_WRITES, CONF_POLL_INTERVAL, CONF_SPECTRUM_INTERVAL, DEFAULT_ACKNOWLEDGED_WRITES,
    DEFAULT_POLL_INTERVAL, DEFAULT_SPECTRUM_INTERVAL, MAX_POLL_INTERVAL, MAX_SPECTRUM_INTERVAL, MIN_POLL_INTERVAL,
)

_MAC = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")
_PREFIXES = ("RC-", "RADIACODE")
ANALYSIS_KEYS = (CONF_LIVE_WINDOW, CONF_INTERVAL, CONF_RETENTION)
DEVICE_KEYS = (CONF_POLL_INTERVAL, CONF_SPECTRUM_INTERVAL)


def normalize_address(text: str) -> str:
    bare = re.sub(r"[^0-9A-F]", "", (text or "").upper())
    return ":".join(bare[i:i + 2] for i in range(0, 12, 2)) if len(bare) == 12 else (text or "").upper().strip()


def default_name(ble_name: str, address: str) -> str:
    m = re.match(r"(?:RC|RADIACODE)[-_ ]?(\d{3}G?)", (ble_name or "").upper())
    return f"Radiacode {m.group(1)}" if m else (ble_name or address)


def _num(lo, hi, unit):
    return NumberSelector(NumberSelectorConfig(min=lo, max=hi, step=1, mode=NumberSelectorMode.BOX,
                                               unit_of_measurement=unit))


def _options_schema(d: dict) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_LIVE_WINDOW, default=d.get(CONF_LIVE_WINDOW, DEFAULT_LIVE_WINDOW)): _num(10, 240, "min"),
        vol.Required(CONF_INTERVAL, default=d.get(CONF_INTERVAL, DEFAULT_INTERVAL)): _num(1, 120, "min"),
        vol.Required(CONF_RETENTION, default=d.get(CONF_RETENTION, DEFAULT_RETENTION)): _num(7, 3650, "d"),
    })


def _device_schema(d: dict) -> dict:
    return {
        vol.Required(CONF_POLL_INTERVAL, default=d.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)):
            _num(MIN_POLL_INTERVAL, MAX_POLL_INTERVAL, "s"),
        vol.Required(CONF_SPECTRUM_INTERVAL, default=d.get(CONF_SPECTRUM_INTERVAL, DEFAULT_SPECTRUM_INTERVAL)):
            _num(0, MAX_SPECTRUM_INTERVAL, "s"),
        vol.Required(CONF_ACKNOWLEDGED_WRITES, default=d.get(CONF_ACKNOWLEDGED_WRITES, DEFAULT_ACKNOWLEDGED_WRITES)): bool,
    }


def _extra_schema(d: dict) -> dict:
    return {
        vol.Optional(CONF_RAIN, description={"suggested_value": d.get(CONF_RAIN)}): EntitySelector(
            EntitySelectorConfig(domain=["sensor", "binary_sensor", "weather"])),
        vol.Optional(CONF_SNOW, description={"suggested_value": d.get(CONF_SNOW)}): EntitySelector(
            EntitySelectorConfig(domain=["sensor", "binary_sensor", "weather"])),
        vol.Optional(CONF_IMPORT_FOLDER, description={"suggested_value": d.get(CONF_IMPORT_FOLDER)}): TextSelector(),
        vol.Required(CONF_BFS, default=bool(d.get(CONF_BFS, False))): bool,
        vol.Optional(CONF_BFS_STATION, description={"suggested_value": d.get(CONF_BFS_STATION)}): TextSelector(),
    }


def default_options() -> dict:
    return {CONF_LIVE_WINDOW: DEFAULT_LIVE_WINDOW, CONF_INTERVAL: DEFAULT_INTERVAL, CONF_RETENTION: DEFAULT_RETENTION,
            CONF_POLL_INTERVAL: DEFAULT_POLL_INTERVAL, CONF_SPECTRUM_INTERVAL: DEFAULT_SPECTRUM_INTERVAL,
            CONF_ACKNOWLEDGED_WRITES: DEFAULT_ACKNOWLEDGED_WRITES}


def entry_title(language: str | None, name: str) -> str:
    base = NAME_DE if (language or "").lower().startswith("de") else NAME
    return f"{base} – {name}"


class RadiacodeAnalysisFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 2

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._name = ""
        self._found: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return RadiacodeAnalysisOptions()

    def _create(self, address: str, name: str, user_input: dict) -> ConfigFlowResult:
        opts = default_options()
        opts.update({k: int(user_input[k]) for k in ANALYSIS_KEYS if k in user_input})
        return self.async_create_entry(title=entry_title(self.hass.config.language, name),
                                       data={CONF_ADDRESS: address, CONF_NAME: name}, options=opts)

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        await self.async_set_unique_id(normalize_address(discovery_info.address))
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self._name = default_name(discovery_info.name, discovery_info.address)
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(self, user_input=None) -> ConfigFlowResult:
        if self._discovery is None:
            return await self.async_step_user()
        if user_input is not None:
            address = normalize_address(self._discovery.address)
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self._create(address, (user_input.get(CONF_NAME) or "").strip() or self._name, user_input)
        schema = vol.Schema({vol.Optional(CONF_NAME, description={"suggested_value": self._name}): TextSelector()}
                            ).extend(_options_schema({}).schema)
        return self.async_show_form(step_id="bluetooth_confirm", data_schema=schema,
                                    description_placeholders={"name": self._discovery.name or self._name})

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = normalize_address(user_input[CONF_ADDRESS])
            if not _MAC.match(address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                name = (user_input.get(CONF_NAME) or "").strip() or self._found.get(address) or address
                return self._create(address, name, user_input)
        current = self._async_current_ids(include_ignore=False)
        self._found = {}
        for info in async_discovered_service_info(self.hass, connectable=False):
            address = normalize_address(info.address)
            if (info.name or "").upper().startswith(_PREFIXES) and address not in current:
                self._found[address] = default_name(info.name, address)
        if self._found:
            field = SelectSelector(SelectSelectorConfig(
                options=[SelectOptionDict(value=a, label=f"{n} ({a})") for a, n in self._found.items()],
                mode=SelectSelectorMode.DROPDOWN, custom_value=True))
            default = next(iter(self._found))
        else:
            field, default = TextSelector(), vol.UNDEFINED
        base = dict(user_input or {})
        schema = vol.Schema({
            vol.Required(CONF_ADDRESS, default=base.get(CONF_ADDRESS, default)): field,
            vol.Optional(CONF_NAME, description={"suggested_value": base.get(CONF_NAME)}): TextSelector(),
        }).extend(_options_schema(base).schema)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class RadiacodeAnalysisOptions(OptionsFlow):
    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            data = {k: int(user_input[k]) for k in ANALYSIS_KEYS + DEVICE_KEYS}
            data[CONF_ACKNOWLEDGED_WRITES] = bool(user_input.get(CONF_ACKNOWLEDGED_WRITES))
            rain = user_input.get(CONF_RAIN) or None
            snow = user_input.get(CONF_SNOW) or None
            folder = (user_input.get(CONF_IMPORT_FOLDER) or "").strip().rstrip("/") or None
            station = re.sub(r"\s", "", str(user_input.get(CONF_BFS_STATION) or ""))
            if folder and (not folder.startswith("/") or not await self.hass.async_add_executor_job(self.hass.config.is_allowed_path, folder)):
                errors[CONF_IMPORT_FOLDER] = "folder_not_allowed"
            if station and not KENN.match(station):
                errors[CONF_BFS_STATION] = "invalid_station"
            if not errors:
                if rain:
                    data[CONF_RAIN] = rain
                if snow:
                    data[CONF_SNOW] = snow
                if folder:
                    data[CONF_IMPORT_FOLDER] = folder
                data[CONF_BFS] = bool(user_input.get(CONF_BFS))
                if station:
                    data[CONF_BFS_STATION] = station
                return self.async_create_entry(data=data)
        cur = {**default_options(), **dict(self.config_entry.options), **(user_input or {})}
        schema = _options_schema(cur).extend({**_device_schema(cur), **_extra_schema(cur)})
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
