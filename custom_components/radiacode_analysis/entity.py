from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import SIGNAL_UPDATE
from .device.const import build_device_info
from .manager import Manager


class RadiacodeAnalysisEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, mgr: Manager, key: str) -> None:
        self.mgr = mgr
        self._attr_unique_id = f"{mgr.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = build_device_info(mgr.address, mgr.device_name or mgr.address)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(
            self.hass, SIGNAL_UPDATE.format(self.mgr.entry.entry_id), self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
