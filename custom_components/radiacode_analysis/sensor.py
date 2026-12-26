from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import sensor as device_sensor
from .entity import RadiacodeAnalysisEntity
from .i18n import T, lang_of, pick

_STATUS = {"läuft": "state.running", "fertig": "state.finished", "abgebrochen": "state.cancelled"}


def _short(text) -> str | None:
    if text is None:
        return None
    return text if len(text) <= 250 else text[:247] + "…"


def _nuclides(res: dict | None, lang: str) -> list[dict]:
    return [{"name": n.get("name_en") if lang == "en" and n.get("name_en") else n["name"], "key": n["key"],
             "group": n["group"], "level": n.get("level"), "sigma": n.get("fit_sigma"),
             "also": pick(n.get("also", []), lang)} for n in (res or {}).get("nuclides", [])]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    mgr = entry.runtime_data
    async_add_entities([LongtermSensor(mgr), LiveSensor(mgr), GainSensor(mgr), MeasurementSensor(mgr),
                        BackgroundSensor(mgr), RadonSensor(mgr), DetectorSensor(mgr)])
    if entry.runtime_data.coordinator is not None:
        await device_sensor.async_setup_entry(hass, entry, async_add_entities)


class LongtermSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:radioactive"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "analysis")

    @property
    def native_value(self):
        return _short(pick((self.mgr.longterm or {}).get("summary"), lang_of(self.hass.config.language)))

    @property
    def extra_state_attributes(self):
        r = self.mgr.longterm or {}
        lang = lang_of(self.hass.config.language)
        return {"category": r.get("category"), "nuclides": _nuclides(r, lang), "basis_hours": r.get("basis_hours"),
                "updated": r.get("updated"), "notes": pick(r.get("notes", []), lang)}


class LiveSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:radar"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "live")

    @property
    def native_value(self):
        return _short(pick((self.mgr.live or {}).get("summary"), lang_of(self.hass.config.language)))

    @property
    def extra_state_attributes(self):
        r = self.mgr.live or {}
        a = self.mgr.artificial
        lang = lang_of(self.hass.config.language)
        return {"category": r.get("category"), "nuclides": _nuclides(r, lang),
                "window_min": round((r.get("window_s") or 0) / 60), "updated": r.get("updated"),
                "notes": pick(r.get("notes", []), lang), "alarm": a["on"], "alarm_names": pick(a["names"], lang)}


class GainSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:tune-variant"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 2
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "gain")

    @property
    def native_value(self):
        c = self.mgr.data.get("calibrations", {}).get(self.mgr.serial)
        return round((c["gain"] - 1) * 100, 3) if c else None

    @property
    def extra_state_attributes(self):
        c = self.mgr.data.get("calibrations", {}).get(self.mgr.serial) or {}
        return {"factor": c.get("gain"), "low_energy_factor": c.get("low"), "updated": c.get("updated"),
                "basis_hours": c.get("basis_hours")}


class MeasurementSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:flask-outline"

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "measurement")

    @property
    def native_value(self):
        lang = lang_of(self.hass.config.language)
        m = self.mgr.data.get("active_measurement")
        if m:
            return pick(T("state.running"), lang)
        last = (self.mgr.data.get("measurements") or [None])[0]
        return pick(T(_STATUS.get(last["status"], "state.finished") if last else "state.ready"), lang)

    @property
    def extra_state_attributes(self):
        lang = lang_of(self.hass.config.language)
        m = self.mgr.data.get("active_measurement")
        if m:
            res = m.get("result") or {}
            tgt = m.get("target_s")
            return {"name": pick(m["name"], lang), "started": m["started"], "elapsed_s": round(m.get("elapsed", 0)),
                    "target_s": tgt, "progress": round(min(1.0, m.get("elapsed", 0) / tgt) * 100) if tgt else None,
                    "summary": pick(res.get("summary"), lang), "category": res.get("category"),
                    "nuclides": _nuclides(res, lang)}
        last = (self.mgr.data.get("measurements") or [None])[0]
        return {"last": {k: pick(v, lang) for k, v in last.items()}} if last else {}


class BackgroundSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:chart-bell-curve"
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 1
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "background")

    @property
    def native_value(self):
        bg = self.mgr.data.get("background")
        return round(float(bg["duration"]) / 3600, 2) if bg else None

    @property
    def extra_state_attributes(self):
        bg = self.mgr.data.get("background") or {}
        return {"since": bg.get("since")}


class RadonSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:home-roof"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "radon")

    @property
    def native_value(self):
        r = self.mgr.radon
        return r["index"] if r else None

    @property
    def extra_state_attributes(self):
        r = self.mgr.radon or {}
        return {"uncertainty": r.get("sigma"), "window_hours": r.get("hours"), "updated": r.get("updated"),
                "elevated": self.mgr.radon_high["on"], "after_rain": self.mgr.radon_high["after_rain"],
                "rain_entity": self.mgr.rain_entity}


class DetectorSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:heart-pulse"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["ok", "resolution", "drift"]

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "detector")

    @property
    def native_value(self):
        status = self.mgr.health_summary()["status"]
        return status if status in self._attr_options else None

    @property
    def extra_state_attributes(self):
        h = self.mgr.health_summary()
        return {"status": h["status"], "resolution_pct": h["resolution"], "reference_resolution_pct": h["reference"],
                "energy_drift_pct": h["drift"], "temperature_coefficient_pct_per_k": h["temp_coef"],
                "temperature_coefficient_uncertainty": h["temp_coef_sigma"], "temperature": h["temperature"],
                "updated": h["updated"]}
