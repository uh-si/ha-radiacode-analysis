from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE, EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.storage import Store

from .const import CARD_FILE, CONF_ADDRESS, DOMAIN, KINDS, STATIC_URL, USAGES, VERSION
from .device.coordinator import RadiaCodeCoordinator
from .device.services import async_setup_services as setup_device_services
from .i18n import LocalizedError, lang_of, set_default_language
from .manager import Manager
from .migrate import ISSUE, async_migrate_entry, old_entries, remove_service_device

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.NUMBER, Platform.SELECT,
             Platform.BUTTON]
__all__ = ["async_migrate_entry"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type RadiacodeConfigEntry = ConfigEntry[Manager]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    from . import http, websocket
    set_default_language(hass.config.language)
    hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, lambda _e: set_default_language(hass.config.language))

    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)])
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url
        add_extra_js_url(hass, f"{STATIC_URL}/{CARD_FILE}?v={VERSION}")
    websocket.async_register(hass)
    hass.http.register_view(http.ImportView())
    hass.http.register_view(http.ReportView())
    hass.http.register_view(http.ExportView())
    _register_services(hass)
    setup_device_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RadiacodeConfigEntry) -> bool:
    address = entry.data[CONF_ADDRESS]
    olds = old_entries(hass, address)
    issue = f"{ISSUE}_{entry.entry_id}"
    if olds:
        ir.async_create_issue(hass, DOMAIN, issue, is_fixable=True, is_persistent=False,
                              severity=ir.IssueSeverity.WARNING, translation_key=ISSUE,
                              translation_placeholders={"name": olds[0].title}, data={"entry_id": entry.entry_id})
    else:
        ir.async_delete_issue(hass, DOMAIN, issue)
    coordinator = None
    if not any(o.disabled_by is None for o in olds):
        coordinator = RadiaCodeCoordinator(hass, entry)
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    mgr = Manager(hass, entry, coordinator)
    await mgr.async_setup()
    entry.runtime_data = mgr
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    remove_service_device(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_reload))
    if coordinator is not None:
        if mgr.data.get("disconnected"):
            await coordinator.async_user_disconnect()

        async def _stop(_event: Event) -> None:
            await coordinator.async_shutdown()
        entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _stop))
        coordinator.async_start_discovery()
    return True


async def _reload(hass: HomeAssistant, entry: RadiacodeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: RadiacodeConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_unload()
        coordinator = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if coordinator is not None:
            await coordinator.async_shutdown()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: RadiacodeConfigEntry) -> None:
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.configuration").async_remove()


def get_manager(hass: HomeAssistant, entry_id: str | None = None) -> Manager:
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if getattr(e, "runtime_data", None)]
    if entry_id:
        entries = [e for e in entries if e.entry_id == entry_id]
    if not entries:
        raise LocalizedError("err.not_loaded")
    return entries[0].runtime_data


def _register_services(hass: HomeAssistant) -> None:
    base = {vol.Optional("entry_id"): cv.string}

    async def start(call: ServiceCall) -> ServiceResponse:
        m = get_manager(hass, call.data.get("entry_id"))
        geo = call.data.get("geometry")
        gid = None
        if geo:
            g = next((x for x in m.data.get("geometries", []) if x["id"] == geo or x["name"] == geo
                      or (isinstance(x["name"], dict) and geo in x["name"].values())), None)
            if g is None:
                raise LocalizedError("err.no_geometry")
            gid = g["id"]
        cal = None
        if call.data.get("calibration"):
            cal = {"mass_g": call.data.get("mass"), "k_pct": call.data.get("potassium", 52.4)}
        return await m.start_measurement(call.data.get("name"), call.data.get("duration"),
                                         call.data.get("mass"), gid, cal, call.data.get("kind"),
                                         call.data.get("intake"), call.data.get("usage"))

    async def report_svc(call: ServiceCall) -> ServiceResponse:
        m = get_manager(hass, call.data.get("entry_id"))
        mid = call.data.get("measurement_id") or next((x["id"] for x in m.data["measurements"]), None)
        if not mid:
            raise LocalizedError("err.meas_not_found")
        return await m.save_report(mid, call.data.get("language") or lang_of(hass.config.language))

    async def stop(call: ServiceCall) -> ServiceResponse:
        return await get_manager(hass, call.data.get("entry_id")).stop_measurement()

    async def cancel(call: ServiceCall) -> None:
        await get_manager(hass, call.data.get("entry_id")).cancel_measurement()

    async def reset_bg(call: ServiceCall) -> None:
        await get_manager(hass, call.data.get("entry_id")).reset_background()

    hass.services.async_register(
        DOMAIN, "start_measurement", start,
        schema=vol.Schema({**base, vol.Optional("name"): cv.string,
                           vol.Optional("duration"): vol.All(vol.Coerce(float), vol.Range(min=10, max=7 * 86400)),
                           vol.Optional("mass"): vol.All(vol.Coerce(float), vol.Range(min=1, max=100000)),
                           vol.Optional("geometry"): cv.string, vol.Optional("calibration"): cv.boolean,
                           vol.Optional("potassium"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=100)),
                           vol.Optional("kind"): vol.In(list(KINDS)), vol.Optional("usage"): vol.In(list(USAGES)),
                           vol.Optional("intake"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100000))}),
        supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(
        DOMAIN, "create_report", report_svc,
        schema=vol.Schema({**base, vol.Optional("measurement_id"): cv.string,
                           vol.Optional("language"): vol.In(["de", "en"])}),
        supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "stop_measurement", stop, schema=vol.Schema(base),
                                 supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "cancel_measurement", cancel, schema=vol.Schema(base))
    async_register_admin_service(hass, DOMAIN, "reset_background", reset_bg, schema=vol.Schema(base))
