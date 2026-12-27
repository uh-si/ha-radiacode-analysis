from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .bfs import ATTRIBUTION
from .const import DOMAIN
from .device import sensor as device_sensor
from .entity import RadiacodeAnalysisEntity
from .i18n import T, lang_of, pick

_STATUS = {"läuft": "state.running", "fertig": "state.finished", "abgebrochen": "state.cancelled"}


def _short(text) -> str | None:
    if text is None:
        return None
    return text if len(text) <= 250 else text[:247] + "…"


def decay_attr(items: list | None, lang: str) -> list[dict]:
    return [{"nuclide": pick(x["name"], lang), "half_life_h": round(x["half_life_s"] / 3600, 2),
             "undetectable_after": x["until"], "hours_left": round(x["seconds"] / 3600, 1)} for x in items or []]


def _nuclides(res: dict | None, lang: str) -> list[dict]:
    return [{"name": n.get("name_en") if lang == "en" and n.get("name_en") else n["name"], "key": n["key"],
             "group": n["group"], "level": n.get("level"), "sigma": n.get("fit_sigma"),
             "also": pick(n.get("also", []), lang)} for n in (res or {}).get("nuclides", [])]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    mgr = entry.runtime_data
    ents = [LongtermSensor(mgr), LiveSensor(mgr), GainSensor(mgr), MeasurementSensor(mgr),
            BackgroundSensor(mgr), RadonSensor(mgr), DetectorSensor(mgr), DoseEstimateSensor(mgr)]
    ents += [DoseSensor(mgr, period, excess) for excess in (False, True) for period in ("day", "month", "year")]
    ents += [RadonAverageSensor(mgr, key) for key in ("24h", "7d", "30d", "1y")]
    if mgr.bfs_on:
        ents += [BfsSensor(mgr), BfsCompareSensor(mgr)]
    else:
        reg = er.async_get(hass)
        for key in BFS_KEYS:
            eid = reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
            if eid:
                reg.async_remove(eid)
    async_add_entities(ents)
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
                "notes": pick(r.get("notes", []), lang), "alarm": a["on"], "alarm_names": pick(a["names"], lang),
                "decay": decay_attr(r.get("decay"), lang)}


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
        st = self.mgr.radon_summary()
        prof = st.get("profile") or {}
        return {"uncertainty": r.get("sigma"), "window_hours": r.get("hours"), "updated": r.get("updated"),
                "elevated": self.mgr.radon_high["on"], "after_rain": self.mgr.radon_high["after_rain"],
                "rain_entity": self.mgr.rain_entity, "rain_effect_pct": st.get("rain_effect"),
                "daily_profile": prof.get("values"), "peak_hour": prof.get("peak_hour"), "low_hour": prof.get("low_hour"),
                "snow": st.get("snow")}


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


BFS_KEYS = ("bfs_dose_rate", "bfs_comparison")
_PERIOD_ICON = {"day": "mdi:calendar-today", "month": "mdi:calendar-month", "year": "mdi:calendar-blank-multiple"}


def _period_start(period: str) -> datetime:
    now = dt_util.now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "month":
        start = start.replace(day=1)
    elif period == "year":
        start = start.replace(month=1, day=1)
    return start


class DoseSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_native_unit_of_measurement = "µSv"
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, mgr, period: str, excess: bool) -> None:
        name = {"day": "today", "month": "month", "year": "year"}[period]
        super().__init__(mgr, f"dose_{name}" + ("_excess" if excess else ""))
        self._period, self._excess = period, excess
        self._attr_icon = "mdi:arrow-up-bold-box-outline" if excess else _PERIOD_ICON[period]
        self._attr_suggested_display_precision = 2 if period == "day" else 1

    @property
    def available(self) -> bool:
        return self.mgr.coordinator is not None

    @property
    def last_reset(self) -> datetime:
        return _period_start(self._period)

    @property
    def native_value(self):
        p = self.mgr.dose_summary().get(self._period) or {}
        v = p.get("excess" if self._excess else "dose")
        return round(v, 4) if v is not None else None

    @property
    def extra_state_attributes(self):
        s = self.mgr.dose_summary()
        p = s.get(self._period) or {}
        out = {"covered_hours": round((p.get("covered_s") or 0) / 3600, 1), "days": p.get("days")}
        if self._period == "day":
            out["coverage_pct"] = round((p.get("coverage") or 0) * 100)
        if self._excess:
            out["baseline_usv_h"] = round(s["baseline"], 4) if s.get("baseline") is not None else None
        return out


class DoseEstimateSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:chart-timeline-variant"
    _attr_native_unit_of_measurement = "mSv/a"
    _attr_suggested_display_precision = 2
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "dose_annual")

    @property
    def available(self) -> bool:
        return self.mgr.coordinator is not None

    @property
    def native_value(self):
        v = self.mgr.dose_summary()["estimate"]["msv_year"]
        return round(v, 3) if v is not None else None

    @property
    def extra_state_attributes(self):
        s = self.mgr.dose_summary()
        e = s["estimate"]
        return {"mean_rate_usv_h": round(e["rate"], 4) if e["rate"] is not None else None,
                "basis_hours": e["basis_hours"],
                "snow_effect_pct": round(s["snow_effect"], 1) if s.get("snow_effect") is not None else None,
                "snow": s.get("snow")}


class RadonAverageSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:home-roof"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 0
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, mgr, period: str) -> None:
        super().__init__(mgr, f"radon_{period}")
        self._period = period

    def _avg(self) -> dict | None:
        return (self.mgr.radon_summary().get("averages") or {}).get(self._period)

    @property
    def native_value(self):
        a = self._avg()
        return a["index"] if a else None

    @property
    def extra_state_attributes(self):
        a = self._avg() or {}
        return {"uncertainty": a.get("sigma"), "basis_hours": a.get("hours")}


class BfsSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:map-marker-radius"
    _attr_native_unit_of_measurement = "µSv/h"
    _attr_suggested_display_precision = 3
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_attribution = ATTRIBUTION

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "bfs_dose_rate")

    @property
    def native_value(self):
        b = self.mgr.bfs_summary() or {}
        return b.get("value") if b.get("name") and not b.get("stale") else None

    @property
    def extra_state_attributes(self):
        b = self.mgr.bfs_summary() or {}
        return {"station": b.get("name"), "station_id": b.get("kenn"), "distance_km": b.get("distance_km"),
                "height_m": b.get("height"), "measured_until": b.get("end"), "cosmic_usv_h": b.get("cosmic"),
                "terrestrial_usv_h": b.get("terrestrial"), "median_7d_usv_h": b.get("median_7d"),
                "change_pct": b.get("station_change"),
                "error": pick(b["error"], lang_of(self.hass.config.language)) if b.get("error") else None}


class BfsCompareSensor(RadiacodeAnalysisEntity, SensorEntity):
    _attr_icon = "mdi:compare-horizontal"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["normal", "local", "regional", "station"]
    _attr_attribution = ATTRIBUTION

    def __init__(self, mgr) -> None:
        super().__init__(mgr, "bfs_comparison")

    @property
    def native_value(self):
        return (self.mgr.bfs_summary() or {}).get("state")

    @property
    def extra_state_attributes(self):
        b = self.mgr.bfs_summary() or {}
        return {"own_change_pct": b.get("own_change"), "station_change_pct": b.get("station_change"),
                "own_usv_h": b.get("own_rate"), "own_baseline_usv_h": b.get("own_baseline"),
                "station_usv_h": b.get("value"), "station_median_7d_usv_h": b.get("median_7d"),
                "ratio_24h": b.get("ratio"), "station": b.get("name")}
