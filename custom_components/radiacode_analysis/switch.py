from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import switch as device_switch
from .entity import RadiacodeAnalysisEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([ConnectionSwitch(entry.runtime_data)])
    if entry.runtime_data.coordinator is not None:
        await device_switch.async_setup_entry(hass, entry, async_add_entities)


class ConnectionSwitch(RadiacodeAnalysisEntity, SwitchEntity):

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "connection")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.mgr.coordinator is not None:
            self.async_on_remove(self.mgr.coordinator.async_add_listener(self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return not self.mgr.data.get("disconnected", False)

    @property
    def icon(self) -> str:
        return "mdi:bluetooth-connect" if self.is_on else "mdi:bluetooth-off"

    @property
    def extra_state_attributes(self):
        c = self.mgr.coordinator
        return {"connected": bool(c and c.is_ble_connected), "monitoring_status": c.monitoring_status if c else None}

    async def async_turn_on(self, **kwargs) -> None:
        await self.mgr.set_connected(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.mgr.set_connected(False)
        self.async_write_ha_state()
