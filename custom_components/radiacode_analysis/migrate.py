from __future__ import annotations

import inspect
import logging

from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH

from .config_flow import _MAC, DEVICE_KEYS, default_options, entry_title, normalize_address
from .const import CONF_ADDRESS, CONF_NAME, CONF_SOURCE_ENTRY, CONF_SPECTRUM_ENTITY, DOMAIN, OLD_DOMAIN
from .device.const import CONF_ACKNOWLEDGED_WRITES, find_device, model_from_name

_LOGGER = logging.getLogger(__name__)
DROP_KEYS = ("ble_connected",)
ISSUE = "old_integration"


def old_entries(hass: HomeAssistant, address: str) -> list[ConfigEntry]:
    return [e for e in hass.config_entries.async_entries(OLD_DOMAIN)
            if normalize_address(e.data.get("address", "")) == address]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.version > 2:
        return False
    if entry.version == 1:
        reg = er.async_get(hass)
        dreg = dr.async_get(hass)
        spec = reg.async_get(entry.data.get(CONF_SPECTRUM_ENTITY) or "")
        src = hass.config_entries.async_get_entry(entry.data.get(CONF_SOURCE_ENTRY) or "")
        if src is None and spec is not None and spec.config_entry_id:
            src = hass.config_entries.async_get_entry(spec.config_entry_id)
        dev = dreg.async_get(spec.device_id) if spec is not None and spec.device_id else None
        address = normalize_address(src.data.get("address", "")) if src else ""
        if not _MAC.match(address) and dev is not None:
            address = next((normalize_address(v) for k, v in dev.connections if k == CONNECTION_BLUETOOTH), "")
        if not _MAC.match(address):
            _LOGGER.error("Cannot migrate %s: the Bluetooth address of the Radiacode device was not found", entry.title)
            return False
        name = (dev.name_by_user or dev.name) if dev is not None else (src.title if src else address)
        data = {CONF_ADDRESS: address, CONF_NAME: name or address}
        if dev is not None and dev.serial_number:
            data["serial"] = dev.serial_number
        old_opts = {k: v for k, v in (src.options if src else {}).items()
                    if k in (*DEVICE_KEYS, CONF_ACKNOWLEDGED_WRITES)}
        options = {**default_options(), **old_opts, **dict(entry.options)}
        title = entry.title if entry.title else entry_title(hass.config.language, data[CONF_NAME])
        hass.config_entries.async_update_entry(entry, data=data, options=options, version=2, unique_id=address,
                                               title=title)
        _LOGGER.info("Migrated %s to version 2 (Bluetooth address %s)", entry.title, address)
    return True


async def async_take_over(hass: HomeAssistant, entry: ConfigEntry) -> int:
    address = entry.data[CONF_ADDRESS]
    olds = old_entries(hass, address)
    for old in olds:
        if old.disabled_by is None:
            await hass.config_entries.async_set_disabled_by(old.entry_id, ConfigEntryDisabler.USER)
    reg = er.async_get(hass)
    dreg = dr.async_get(hass)
    name = entry.data.get(CONF_NAME) or address
    info = {"identifiers": {(DOMAIN, address)}, "connections": {(CONNECTION_BLUETOOTH, address)}, "name": name,
            "manufacturer": "Radiacode", "model": model_from_name(name)}
    old_dev = next((d for d in (find_device(hass, (OLD_DOMAIN, address), o.entry_id) for o in olds) if d), None)
    target = old_dev or dreg.async_get_or_create(config_entry_id=entry.entry_id, **info)
    moved = 0
    for old in olds:
        for ent in list(er.async_entries_for_config_entry(reg, old.entry_id)):
            uid = ent.unique_id
            prefix = f"{address}-"
            key = uid[len(prefix):] if uid.upper().startswith(prefix) else None
            if key is None or key in DROP_KEYS:
                reg.async_remove(ent.entity_id)
                continue
            mine = reg.async_get_entity_id(ent.domain, DOMAIN, uid)
            if mine is not None:
                reg.async_remove(mine)
            kwargs = {} if ent.device_id == target.id else {"new_device_id": target.id}
            reg.async_update_entity_platform(ent.entity_id, DOMAIN, new_config_entry_id=entry.entry_id, **kwargs)
            moved += 1
    if old_dev is not None:
        _adopt_device(hass, entry, old_dev, info)
    for old in olds:
        await hass.config_entries.async_remove(old.entry_id)
    _LOGGER.info("Took over %d entities from the Radiacode integration", moved)
    return moved


def _adopt_device(hass: HomeAssistant, entry: ConfigEntry, old_dev: dr.DeviceEntry, info: dict) -> dr.DeviceEntry:
    reg = er.async_get(hass)
    dreg = dr.async_get(hass)
    address = entry.data[CONF_ADDRESS]
    old_dev = dreg.async_get(old_dev.id) or old_dev
    area, user_name = old_dev.area_id, old_dev.name_by_user
    ours = find_device(hass, (DOMAIN, address), entry.entry_id)
    if ours is not None and ours.id != old_dev.id:
        for ent in er.async_entries_for_device(reg, ours.id, include_disabled_entities=True):
            reg.async_update_entity(ent.entity_id, device_id=old_dev.id)
        area, user_name = area or ours.area_id, user_name or ours.name_by_user
        dreg.async_remove_device(ours.id)
    if "new_config_entry_id" in inspect.signature(dreg.async_update_device).parameters:
        move = {"new_config_entry_id": entry.entry_id}
    else:
        move = {"add_config_entry_id": entry.entry_id}
    if old_dev.disabled_by == dr.DeviceEntryDisabler.CONFIG_ENTRY:
        move["disabled_by"] = None
    return dreg.async_update_device(
        old_dev.id, new_identifiers=info["identifiers"], manufacturer=info["manufacturer"],
        model=info["model"] or old_dev.model, area_id=area, name_by_user=user_name, **move)


def remove_service_device(hass: HomeAssistant, entry: ConfigEntry) -> None:
    dreg = dr.async_get(hass)
    dev = find_device(hass, (DOMAIN, entry.entry_id), entry.entry_id)
    if dev is None:
        return
    if er.async_entries_for_device(er.async_get(hass), dev.id, include_disabled_entities=True):
        return
    dreg.async_remove_device(dev.id)
