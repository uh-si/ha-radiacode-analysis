from __future__ import annotations

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, KINDS, SIGNAL_UPDATE, USAGES
from .i18n import LocalizedError, lang_of, name_of, pick

P = f"{DOMAIN}/"
EID = {vol.Optional("entry_id"): str, vol.Optional("lang"): str}
SAMPLE = {vol.Optional("kind"): vol.In(list(KINDS)), vol.Optional("usage"): vol.In(list(USAGES)),
          vol.Optional("intake_g_week"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=0, max=100000)))}


def _mgr(hass, msg):
    from . import get_manager
    return get_manager(hass, msg.get("entry_id"))


def _wrap(fn):
    async def inner(hass, connection, msg):
        lang = lang_of(msg.get("lang") or hass.config.language)
        try:
            result = await fn(hass, {**msg, "_admin": bool(connection.user and connection.user.is_admin)})
        except LocalizedError as err:
            connection.send_error(msg["id"], "failed", err.text(lang))
            return
        except HomeAssistantError as err:
            connection.send_error(msg["id"], "failed", str(err))
            return
        except ValueError as err:
            txt = getattr(err, "txt", None)
            connection.send_error(msg["id"], "invalid", pick(txt, lang) if txt else str(err))
            return
        connection.send_result(msg["id"], result)
    return inner


_MEMBERS: dict | None = None


def _library_members(db) -> dict:
    global _MEMBERS
    if _MEMBERS is not None:
        return _MEMBERS
    out: dict = {}
    for key, v in db.library.items():
        root = v.get("parent")
        if not root:
            continue
        stop = set(v.get("stop") or [])
        seen, todo = set(), [root]
        while todo:
            sym = todo.pop()
            if sym in seen or sym in stop:
                continue
            seen.add(sym)
            out.setdefault(sym, (key, name_of(v)))
            for child, br, _mode in db.transitions.get(sym, []):
                if child and br >= 0.01:
                    todo.append(child)
    _MEMBERS = out
    return out


@callback
def async_register(hass: HomeAssistant) -> None:
    def reg(name, schema, fn, admin=False):
        handler = websocket_api.async_response(_wrap(fn))
        if admin:
            handler = websocket_api.require_admin(handler)
        handler = websocket_api.websocket_command({vol.Required("type"): P + name, **EID, **schema})(handler)
        websocket_api.async_register_command(hass, handler)

    async def state(hass, msg):
        return _mgr(hass, msg).state()

    async def spectrum(hass, msg):
        return _mgr(hass, msg).current_spectrum()

    async def spectrogram(hass, msg):
        return await _mgr(hass, msg).spectrogram(float(msg.get("hours", 24)))

    async def result(hass, msg):
        m = _mgr(hass, msg)
        return {"longterm": m.longterm, "live": m.live}

    async def lookup(hass, msg):
        m = _mgr(hass, msg)
        e = float(msg["energy"])
        win = float(msg.get("window") or max(3.0, float(m.analyzer.fwhm(e)) * 0.6))
        min_hl = float(msg.get("min_half_life", 3600))
        min_int = float(msg.get("min_intensity", 0.005))

        def run() -> dict:
            known = _library_members(m.db)
            lines = [x for x in m.db.lookup(e, win, min_int, 0.0, limit=100000)
                     if x["symbol"] in known or x["half_life"] is None or x["half_life"] >= min_hl]
            for x in lines:
                lib = known.get(x["symbol"])
                x["library"] = lib[1] if lib else None
                x["library_key"] = lib[0] if lib else None
            lines.sort(key=lambda x: (x["library"] is None, -x["intensity"] * (1 - min(abs(x["energy"] - e) / win, 1) * 0.5)))
            return {"energy": e, "window": win, "lines": lines[:80]}
        return await hass.async_add_executor_job(run)

    async def search(hass, msg):
        res = await hass.async_add_executor_job(_mgr(hass, msg).db.search, msg["query"])
        return res[:100]

    async def detail(hass, msg):
        m = _mgr(hass, msg)
        d = await hass.async_add_executor_job(m.db.detail, msg["symbol"])
        if d is None:
            raise LocalizedError("err.nuclide_not_found")
        return d

    async def wiki_list(hass, msg):
        return await hass.async_add_executor_job(_mgr(hass, msg).db.wiki_list)

    async def library(hass, msg):
        m = _mgr(hass, msg)
        out = []
        for k, v in m.db.library.items():
            lines = sorted(m.db.library_lines(k).items(), key=lambda x: -x[1])[:8]
            out.append({"key": k, "name": v["name"], "name_en": v.get("name_en"), "group": v["group"],
                        "src": v.get("src", ""), "src_en": v.get("src_en", ""),
                        "short": v.get("short", k), "short_en": v.get("short_en", k),
                        "parent": v.get("parent"), "lines": [[round(e, 1), round(i, 4)] for e, i in lines]})
        return out

    async def check(hass, msg):
        m = _mgr(hass, msg)
        peaks = (m.longterm or {}).get("peaks", [])
        src = msg.get("source", "longterm")
        if src == "live":
            peaks = (m.live or {}).get("peaks", [])
        return m.analyzer.check_nuclide(msg["symbol"], peaks)

    async def m_start(hass, msg):
        cal = {"mass_g": msg.get("mass_g"), "k_pct": msg.get("k_pct", 52.4)} if msg.get("calibrate") else None
        return await _mgr(hass, msg).start_measurement(msg.get("name"), msg.get("duration"), msg.get("mass_g"),
                                                       msg.get("geometry_id"), cal, msg.get("kind"),
                                                       msg.get("intake_g_week"), msg.get("usage"))

    async def m_activity(hass, msg):
        return await _mgr(hass, msg).recompute_activity(msg["measurement_id"], msg["mass_g"], msg["geometry_id"],
                                                        msg.get("kind"), msg.get("intake_g_week"), msg.get("usage"))

    async def geo_delete(hass, msg):
        await _mgr(hass, msg).delete_geometry(msg["geometry_id"])
        return {"ok": True}

    async def report_save(hass, msg):
        return await _mgr(hass, msg).save_report(msg["measurement_id"], lang_of(msg.get("lang") or hass.config.language))

    async def sp_get(hass, msg):
        return await _mgr(hass, msg).get_spectrum(msg["source"], msg.get("ref_id"), msg.get("item", 0),
                                                  msg.get("part", "spectrum"))

    async def m_stop(hass, msg):
        return await _mgr(hass, msg).stop_measurement()

    async def m_cancel(hass, msg):
        await _mgr(hass, msg).cancel_measurement()
        return {"ok": True}

    async def m_get(hass, msg):
        r = await _mgr(hass, msg).get_measurement(msg["measurement_id"])
        if r is None:
            raise LocalizedError("err.meas_not_found")
        return r

    async def m_delete(hass, msg):
        await _mgr(hass, msg).delete_measurement(msg["measurement_id"])
        return {"ok": True}

    async def i_get(hass, msg):
        r = await _mgr(hass, msg).get_import(msg["import_id"])
        if r is None:
            raise LocalizedError("err.import_not_found")
        return r

    async def i_delete(hass, msg):
        await _mgr(hass, msg).delete_import(msg["import_id"])
        return {"ok": True}

    async def refresh(hass, msg):
        ok = await _mgr(hass, msg).refresh_from_device()
        return {"ok": ok}

    async def reset_bg(hass, msg):
        await _mgr(hass, msg).reset_background()
        return {"ok": True}

    async def bg_set(hass, msg):
        return await _mgr(hass, msg).set_background(msg["source"], msg["ref_id"], msg.get("item", 0),
                                                    msg.get("part", "spectrum"), msg.get("mode", "fixed"))

    async def bg_restore(hass, msg):
        await _mgr(hass, msg).restore_previous_background()
        return {"ok": True}

    async def sp_save(hass, msg):
        return await _mgr(hass, msg).save_spectrum(msg.get("what", "device"), msg.get("name") or None)

    reg("state", {}, state)
    reg("spectrum", {}, spectrum)
    reg("spectrogram", {vol.Optional("hours", default=24): vol.All(vol.Coerce(float), vol.Range(min=0.25, max=24 * 366))},
        spectrogram)
    reg("result", {}, result)
    reg("lookup", {vol.Required("energy"): vol.Coerce(float), vol.Optional("window"): vol.Coerce(float),
                   vol.Optional("min_intensity"): vol.Coerce(float), vol.Optional("min_half_life"): vol.Coerce(float)},
        lookup)
    reg("nuclide_search", {vol.Required("query"): str}, search)
    reg("nuclide_detail", {vol.Required("symbol"): str}, detail)
    reg("wiki_list", {}, wiki_list)
    reg("library", {}, library)
    reg("check", {vol.Required("symbol"): str, vol.Optional("source"): str}, check)
    reg("measurement_start", {vol.Optional("name"): str,
                              vol.Optional("duration"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=10, max=7 * 86400))),
                              vol.Optional("mass_g"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=1, max=100000))),
                              vol.Optional("geometry_id"): vol.Any(None, str), vol.Optional("calibrate"): bool,
                              vol.Optional("k_pct"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=100)), **SAMPLE},
        m_start)
    reg("measurement_activity", {vol.Required("measurement_id"): str,
                                 vol.Required("mass_g"): vol.All(vol.Coerce(float), vol.Range(min=1, max=100000)),
                                 vol.Required("geometry_id"): str, **SAMPLE}, m_activity)
    reg("geometry_delete", {vol.Required("geometry_id"): str}, geo_delete, admin=True)
    reg("report_save", {vol.Required("measurement_id"): str}, report_save)
    reg("spectrum_get", {vol.Required("source"): vol.In(["device", "background", "import", "measurement"]),
                         vol.Optional("ref_id"): str, vol.Optional("item", default=0): vol.All(vol.Coerce(int), vol.Range(min=0)),
                         vol.Optional("part", default="spectrum"): vol.In(["spectrum", "background"])}, sp_get)
    reg("measurement_stop", {}, m_stop)
    reg("measurement_cancel", {}, m_cancel)
    reg("measurement_get", {vol.Required("measurement_id"): str}, m_get)
    reg("measurement_delete", {vol.Required("measurement_id"): str}, m_delete, admin=True)
    reg("import_get", {vol.Required("import_id"): str}, i_get)
    reg("import_delete", {vol.Required("import_id"): str}, i_delete, admin=True)
    reg("refresh", {}, refresh)
    reg("reset_background", {}, reset_bg, admin=True)

    @websocket_api.websocket_command({vol.Required("type"): P + "subscribe", **EID})
    @callback
    def subscribe(hass, connection, msg):
        try:
            m = _mgr(hass, msg)
        except HomeAssistantError as err:
            connection.send_error(msg["id"], "failed", str(err))
            return

        @callback
        def forward():
            connection.send_message(websocket_api.event_message(msg["id"], {"updated": True}))
        connection.subscriptions[msg["id"]] = async_dispatcher_connect(
            hass, SIGNAL_UPDATE.format(m.entry.entry_id), forward)
        connection.send_result(msg["id"])
    websocket_api.async_register_command(hass, subscribe)
    reg("background_set", {vol.Required("source"): vol.In(["measurement", "import"]), vol.Required("ref_id"): str,
                           vol.Optional("item", default=0): vol.All(vol.Coerce(int), vol.Range(min=0)),
                           vol.Optional("part", default="spectrum"): vol.In(["spectrum", "background"]),
                           vol.Optional("mode", default="fixed"): vol.In(["fixed", "continue"])}, bg_set, admin=True)
    reg("background_restore", {}, bg_restore, admin=True)

    async def t_list(hass, msg):
        res = _mgr(hass, msg).tracks_overview()
        if not msg.get("_admin"):
            res["webhook"] = None
        return res

    async def t_get(hass, msg):
        return await _mgr(hass, msg).get_track(msg["track_id"])

    async def t_grid(hass, msg):
        return await _mgr(hass, msg).track_grid(msg.get("start"), msg.get("end"), msg.get("level", 0))

    async def t_delete(hass, msg):
        await _mgr(hass, msg).delete_track(msg["track_id"])
        return {"ok": True}

    async def hook_renew(hass, msg):
        return await _mgr(hass, msg).renew_webhook()

    reg("tracks", {}, t_list)
    reg("track_get", {vol.Required("track_id"): str}, t_get)
    reg("track_grid", {vol.Optional("start"): vol.Any(None, vol.Coerce(float)), vol.Optional("end"): vol.Any(None, vol.Coerce(float)),
                       vol.Optional("level", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=3))}, t_grid)
    reg("track_delete", {vol.Required("track_id"): str}, t_delete, admin=True)
    reg("webhook_renew", {}, hook_renew, admin=True)
    reg("spectrum_save", {vol.Optional("what", default="device"): vol.In(["device", "background"]),
                          vol.Optional("name"): str}, sp_save)
