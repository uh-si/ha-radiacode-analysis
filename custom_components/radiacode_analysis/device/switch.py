from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_ADDRESS,
    CONF_NAME,
    DOMAIN,
    SWITCH_BLE_CONNECTED,
    SWITCH_SOUND_ON,
    SWITCH_VIBRO_ON,
    SWITCH_DISPLAY_ON,
    SWITCH_BACKLIGHT_ON,
    build_device_info,
)
from .coordinator import RadiaCodeCoordinator
from .errors import run_action
from .radiacode_ble.protocol import VSFR

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class RadiaCodeSwitchDescription(SwitchEntityDescription):

    vsfr_id: int = 0


SWITCH_DESCRIPTIONS: tuple[RadiaCodeSwitchDescription, ...] = (
    RadiaCodeSwitchDescription(
        key=SWITCH_SOUND_ON,
        translation_key="sound_on",
        icon="mdi:volume-high",
        entity_category=EntityCategory.CONFIG,
        vsfr_id=VSFR.SOUND_ON,
    ),
    RadiaCodeSwitchDescription(
        key=SWITCH_VIBRO_ON,
        translation_key="vibro_on",
        icon="mdi:vibrate",
        entity_category=EntityCategory.CONFIG,
        vsfr_id=VSFR.VIBRO_ON,
    ),
    RadiaCodeSwitchDescription(
        key=SWITCH_DISPLAY_ON,
        translation_key="display_on",
        icon="mdi:monitor",
        entity_category=EntityCategory.CONFIG,
        vsfr_id=VSFR.DISP_ON,
    ),
    RadiaCodeSwitchDescription(
        key=SWITCH_BACKLIGHT_ON,
        translation_key="display_backlight_on",
        icon="mdi:brightness-6",
        entity_category=EntityCategory.CONFIG,
        vsfr_id=VSFR.DISP_BACKLT_ON,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RadiaCodeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list = []
    entities.extend(
        RadiaCodeSwitch(coordinator, entry, desc)
        for desc in SWITCH_DESCRIPTIONS
    )
    async_add_entities(entities)


class RadiaCodeSwitch(CoordinatorEntity[RadiaCodeCoordinator], SwitchEntity):

    entity_description: RadiaCodeSwitchDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
        description: RadiaCodeSwitchDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-{description.key}"
        self._attr_device_info = build_device_info(
            entry.data[CONF_ADDRESS],
            entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]),
        )

    @property
    def available(self) -> bool:
        return self.coordinator.controls_available and self.is_on is not None

    @property
    def is_on(self) -> Optional[bool]:
        return getattr(
            self.coordinator.settings,
            self.entity_description.key,
            None,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await run_action(self.coordinator, self.coordinator.async_write_setting(
            self.entity_description.vsfr_id, 1
        ), "write")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await run_action(self.coordinator, self.coordinator.async_write_setting(
            self.entity_description.vsfr_id, 0
        ), "write")


class RadiaCodeConnectionSwitch(CoordinatorEntity[RadiaCodeCoordinator], SwitchEntity):

    _attr_has_entity_name = True
    _attr_translation_key = "ble_connection"
    _attr_icon = "mdi:bluetooth-connect"

    def __init__(
        self,
        coordinator: RadiaCodeCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data[CONF_ADDRESS]}-{SWITCH_BLE_CONNECTED}"
        self._attr_device_info = build_device_info(
            entry.data[CONF_ADDRESS],
            entry.data.get(CONF_NAME, entry.data[CONF_ADDRESS]),
        )

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return not self.coordinator.user_disconnected

    @property
    def icon(self) -> str:
        return "mdi:bluetooth-connect" if self.is_on else "mdi:bluetooth-off"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_user_reconnect()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_user_disconnect()
