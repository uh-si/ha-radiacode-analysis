from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_BFS_STATION, CONF_IMPORT_FOLDER, CONF_RAIN, CONF_SNOW, VERSION
from .device import diagnostics as device_diagnostics
from .i18n import pick
from .migrate import old_entries


def _summary(r: dict | None, lang: str) -> dict | None:
    if not r:
        return None
    return {"category": r.get("category"), "summary": pick(r.get("summary"), lang), "updated": r.get("updated"),
            "nuclides": [{"key": n.get("key"), "level": n.get("level"), "group": n.get("group"),
                          "fit_sigma": n.get("fit_sigma")} for n in r.get("nuclides", [])]}


def _background(bg: dict | None) -> dict | None:
    if not bg:
        return None
    src = bg.get("source") or {}
    return {"mode": bg.get("mode", "auto"), "hours": round(float(bg.get("duration") or 0) / 3600, 2),
            "since": bg.get("since"), "source_kind": src.get("kind")}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    mgr = entry.runtime_data
    d = mgr.data
    lang = "en"
    cal = d.get("calibrations", {}).get(mgr.serial) or {}
    device = None
    if mgr.coordinator is not None:
        device = await device_diagnostics.async_get_config_entry_diagnostics(hass, entry)
    return {
        "version": VERSION,
        "options": {k: v for k, v in entry.options.items()
                    if k not in (CONF_IMPORT_FOLDER, CONF_RAIN, CONF_SNOW, CONF_BFS_STATION)},
        "rain_entity_set": bool(entry.options.get(CONF_RAIN)),
        "snow_entity_set": bool(entry.options.get(CONF_SNOW)),
        "bfs_station_set": bool(entry.options.get(CONF_BFS_STATION)),
        "language": hass.config.language,
        "model": mgr.model,
        "device_found": bool(mgr.serial),
        "connected_by_user": not d.get("disconnected", False),
        "old_integration_entries": len(old_entries(hass, mgr.address)),
        "calibration": {"gain": cal.get("gain"), "low": cal.get("low"), "basis_hours": cal.get("basis_hours"),
                        "updated": cal.get("updated")},
        "background": _background(d.get("background")),
        "background_prev": _background(d.get("background_prev")),
        "analysis": _summary(mgr.longterm, lang),
        "live": _summary(mgr.live, lang),
        "artificial": {"on": mgr.artificial.get("on"), "since": mgr.artificial.get("since")},
        "last_error": pick(mgr.last_error, lang) if mgr.last_error else None,
        "last_error_at": mgr.last_error_at,
        "spectrogram_rows": len(mgr.rows),
        "measurements": len(d.get("measurements") or []),
        "active_measurement": bool(d.get("active_measurement")),
        "imports": len(d.get("imports") or []),
        "geometries": len(d.get("geometries") or []),
        "health_points": len(d.get("health") or []),
        "radon": mgr.radon,
        "radon_hours": len((d.get("radon_stats") or {}).get("hours") or []),
        "dose_hours": len((d.get("dose") or {}).get("hours") or []),
        "dose_days": len((d.get("dose") or {}).get("days") or []),
        "bfs": {"enabled": mgr.bfs_on, "station_found": bool((mgr.bfs or {}).get("station")),
                "error": (mgr.bfs or {}).get("error")},
        "import_folder_set": bool(mgr.import_folder),
        "device": device,
    }
