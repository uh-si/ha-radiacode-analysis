from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ALARM_KEYS, DOMAIN
from .device.const import ALARM_STATE_L1, ALARM_STATE_L2
from .device.sensor import ALARM_KINDS, alarm_available, alarm_state
from .device import binary_sensor as device_binary_sensor
from .entity import RadiacodeAnalysisEntity
from .i18n import T, lang_of, pick
from .sensor import decay_attr


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    mgr = entry.runtime_data
    async_add_entities([ArtificialSensor(mgr), AlarmSensor(mgr), RadonHighSensor(mgr)])
    if entry.runtime_data.coordinator is not None:
        await device_binary_sensor.async_setup_entry(hass, entry, async_add_entities)


class ArtificialSensor(RadiacodeAnalysisEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:radioactive-circle"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "artificial")

    def _meas_names(self) -> list[str]:
        lang = lang_of(self.hass.config.language)
        m = self.mgr.data.get("active_measurement")
        res = (m or {}).get("result") or {}
        return [n.get("name_en") if lang == "en" and n.get("name_en") else n["name"] for n in res.get("nuclides", [])
                if n.get("group") != "natürlich" and n.get("level") == "sicher"]

    @property
    def is_on(self) -> bool:
        return bool(self.mgr.artificial["on"] or self._meas_names())

    @property
    def extra_state_attributes(self):
        a = self.mgr.artificial
        lang = lang_of(self.hass.config.language)
        names = list(dict.fromkeys(pick(a["names"], lang) + self._meas_names()))
        src = pick(a["source"], lang) or (pick(T("src.measurement"), lang) if self._meas_names() else "")
        m = self.mgr.data.get("active_measurement")
        decay = ((m or {}).get("result") or {}).get("decay") if self._meas_names() else (self.mgr.live or {}).get("decay")
        return {"nuclides": names, "source": src, "since": a["since"] if a["on"] else None,
                "decay": decay_attr(decay if self.is_on else None, lang)}


class AlarmSensor(RadiacodeAnalysisEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY
    _attr_icon = "mdi:alarm-light-outline"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "alarm")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.mgr.coordinator is not None:
            self.async_on_remove(self.mgr.coordinator.async_add_listener(self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    def _active(self) -> list[tuple[str, str]]:
        c = self.mgr.coordinator
        if c is None:
            return []
        out = []
        for kind in ALARM_KINDS:
            st = alarm_state(c, kind) if alarm_available(c, kind) else None
            if st in (ALARM_STATE_L1, ALARM_STATE_L2):
                out.append((kind, st))
        return out

    @property
    def available(self) -> bool:
        c = self.mgr.coordinator
        return c is not None and any(alarm_available(c, k) and alarm_state(c, k) is not None for k in ALARM_KINDS)

    @property
    def is_on(self) -> bool:
        return bool(self._active())

    @property
    def extra_state_attributes(self):
        act = self._active()
        reg = er.async_get(self.hass)
        ids = {k: reg.async_get_entity_id("sensor", DOMAIN, f"{self.mgr.address}-{key}")
               for k, key in zip(ALARM_KINDS, ALARM_KEYS, strict=True)}
        return {"alarms": [{"kind": k, "state": st, "level": int(st[1]), "entity_id": ids.get(k)} for k, st in act],
                "level": max((int(st[1]) for _, st in act), default=None)}


class RadonHighSensor(RadiacodeAnalysisEntity, BinarySensorEntity):
    _attr_icon = "mdi:home-alert"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "radon_high")

    @property
    def is_on(self) -> bool:
        return bool(self.mgr.radon_high["on"])

    @property
    def extra_state_attributes(self):
        h, r = self.mgr.radon_high, self.mgr.radon or {}
        return {"radon_pct": r.get("index"), "uncertainty": r.get("sigma"), "since": h["since"],
                "after_rain": h["after_rain"]}
