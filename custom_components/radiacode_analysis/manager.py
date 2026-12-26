from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import re
import time
import uuid
from collections import deque
from datetime import datetime, timedelta

import numpy as np

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import UpdateFailed

from . import export, processing, quant, report
from .analysis import Analyzer, Spectrum, _nm
from .device.const import find_device
from .const import (
    CONF_ADDRESS, CONF_IMPORT_FOLDER, CONF_INTERVAL, CONF_LIVE_WINDOW, CONF_NAME, CONF_RAIN, CONF_RETENTION,
    DATA_DIR, DEFAULT_INTERVAL, DEFAULT_LIVE_WINDOW, DEFAULT_RETENTION, DOMAIN, IMPORT_SUFFIXES, MAX_IMPORT_BYTES,
    REPORT_DIR, SIGNAL_UPDATE, STORE_VERSION, VERSION,
)
from .i18n import LocalizedError, T, cat, name_of, pick, same
from .importers import ImportError_
from .nucdb import NuclideDB

_LOGGER = logging.getLogger(__name__)

MEASURE_POLL = 30
MIN_LIVE_S = 300
MIN_BG_S = 6 * 3600
MIN_SET_BG_S = 3600
GAP_S = 15 * 60
RADON_WINDOW = 3 * 3600
RADON_MIN = 3600
HEALTH_WINDOW = 6 * 3600
HEALTH_EVERY = 3600
HEALTH_DAYS = 90
HEALTH_REF_POINTS = 24
SCAN_EVERY = 60
RAIN_STATES = ("rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail")
_ID = re.compile(r"[0-9a-f]{12}")


def _ts(value) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value)).timestamp()
    except (TypeError, ValueError):
        return time.time()


def _now_txt() -> dict:
    d = datetime.now()
    return {"de": d.strftime("%d.%m.%Y %H:%M"), "en": d.strftime("%m/%d/%Y, %I:%M %p")}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


class Manager:

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator=None) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        opts = {**entry.data, **entry.options}
        self.address: str = entry.data.get(CONF_ADDRESS, "")
        self.live_window = int(opts.get(CONF_LIVE_WINDOW, DEFAULT_LIVE_WINDOW)) * 60
        self.interval = int(opts.get(CONF_INTERVAL, DEFAULT_INTERVAL)) * 60
        self.retention = int(opts.get(CONF_RETENTION, DEFAULT_RETENTION))
        self.dir = hass.config.path(DATA_DIR)
        self.store = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.data: dict = {}
        self.db: NuclideDB | None = None
        self.analyzer: Analyzer | None = None
        self.serial = ""
        self.model: str | None = None
        self.device_name = entry.data.get(CONF_NAME) or entry.title
        self.spectrum: dict | None = None
        self.longterm: dict | None = None
        self.live: dict | None = None
        self.rows: deque = deque()
        self.artificial = {"on": False, "since": None, "names": [], "hits": 0, "misses": 0, "source": ""}
        self._prev: tuple[np.ndarray, float] | None = None
        self._prev_t = 0.0
        self._prev_t_before = 0.0
        self._last_key = None
        self._last_longterm = 0.0
        self._lock = asyncio.Lock()
        self._unsubs: list = []
        self._poll_task: asyncio.Task | None = None
        self.last_error: dict | None = None
        self.last_error_at: str | None = None
        self.rain_entity: str | None = opts.get(CONF_RAIN) or None
        self.import_folder: str = (opts.get(CONF_IMPORT_FOLDER) or "").strip()
        self._last_spec = None
        self.temps: deque = deque(maxlen=4000)
        self.radon: dict | None = None
        self.radon_high = {"on": False, "since": None, "after_rain": False}
        self.last_rain: float | None = None
        self.scan = {"last": None, "count": 0, "error": None}
        self._scanning = False
        self._last_health = 0.0
        self._rn_lines: tuple[dict, dict] = ({}, {})
        self._keep_s = max(self.live_window + 3600, HEALTH_WINDOW + 900, RADON_WINDOW + 900)

    async def async_setup(self) -> None:
        self.db = await self.hass.async_add_executor_job(NuclideDB)
        stored = await self.store.async_load() or {}
        self.data = {"calibrations": {}, "background": None, "background_prev": None, "measurements": [],
                     "imports": [], "active_measurement": None, "prev": None, "geometries": [], "health": [],
                     "auto_imports": {}, **stored}
        if self.data["health"]:
            self._last_health = float(self.data["health"][-1]["t"])
        self._detect_device()
        self.analyzer = Analyzer(self.db, self.model)
        self._an_model = self.model
        self._rn_lines = quant.radon_lines(self.db)
        prev = self.data.get("prev")
        if prev and prev.get("counts"):
            self._prev = (np.asarray(prev["counts"], float), float(prev["duration"]))
            self._prev_t = float(prev.get("t") or 0.0)
            if prev.get("cal"):
                a0, a1, a2 = prev["cal"]
                self.spectrum = {"counts": self._prev[0].copy(), "duration": self._prev[1], "a0": float(a0),
                                 "a1": float(a1), "a2": float(a2), "t": self._prev_t}
        await self.hass.async_add_executor_job(self._load_recent_rows)
        if self.coordinator is not None:
            self._unsubs.append(self.coordinator.async_add_listener(self._on_coordinator))
        self._unsubs.append(async_track_time_interval(self.hass, self._housekeeping, timedelta(hours=1)))
        if self.rain_entity:
            self._unsubs.append(async_track_state_change_event(self.hass, [self.rain_entity], self._on_rain))
            st_rain = self.hass.states.get(self.rain_entity)
            if st_rain is not None and self._is_rain(st_rain, None):
                self.last_rain = time.time()
        if self.import_folder:
            self._unsubs.append(async_track_time_interval(self.hass, self._scan_folder, timedelta(seconds=SCAN_EVERY)))
            self.entry.async_create_background_task(self.hass, self._scan_folder(), f"{DOMAIN}_scan")
        if self.data.get("active_measurement"):
            self._start_polling()
        if self.spectrum is not None:
            self._schedule_initial_longterm()

    async def set_connected(self, on: bool) -> None:
        c = self.coordinator
        self.data["disconnected"] = not on
        await self._save(now=True)
        if c is not None:
            if on:
                await c.async_user_reconnect()
            else:
                await c.async_user_disconnect()
        self._notify()

    def _schedule_initial_longterm(self) -> None:
        async def _initial() -> None:
            if self.longterm is None and self.spectrum is not None:
                await self._run_longterm()
                self._notify()
        self.entry.async_create_background_task(self.hass, _initial(), f"{DOMAIN}_initial")

    async def async_unload(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()
        if self._poll_task:
            self._poll_task.cancel()
        await self._save(now=True)

    def _detect_device(self) -> None:
        serial = (self.coordinator.serial_number if self.coordinator is not None else None) or ""
        serial = serial or self.data.get("serial") or self.entry.data.get("serial") or ""
        if serial and self.data.get("serial") != serial:
            self.data["serial"] = serial
        self.serial = serial
        model = processing.model_of(serial)
        if not model:
            text = " ".join(filter(None, [self.device_name or "", self.entry.title]))
            m = re.search(r"(\d{3})\s*(G?)\b", text)
            model = f"RC-{m.group(1)}{m.group(2).upper()}" if m else None
        self.model = model
        if not self.serial:
            self.serial = self.model or "radiacode"

    @callback
    def _on_coordinator(self) -> None:
        c = self.coordinator
        if c is None or c.data is None:
            return
        if c.serial_number and c.serial_number != self.data.get("serial"):
            old = self.serial
            self._detect_device()
            if old != self.serial and self.analyzer is not None and self._an_model != self.model:
                self._an_model = self.model
                self.analyzer = Analyzer(self.db, self.model)
        sp = c.data.spectrum
        if sp is None or sp is self._last_spec or sp.truncated or not sp.counts:
            return
        if not (c.serial_number or self.data.get("serial") or self.entry.data.get("serial")):
            return
        self._last_spec = sp
        acquired = c.spectrum_entity_attributes.get("acquired_at") or time.time()
        self.hass.async_create_task(self._ingest(list(sp.counts), sp.duration_s, sp.a0, sp.a1, sp.a2, acquired,
                                                 len(sp.counts)))

    async def _save(self, now: bool = False) -> None:
        if self._prev is not None:
            self.data["prev"] = {"counts": [int(x) for x in self._prev[0]], "duration": self._prev[1], "t": self._prev_t}
            if self.spectrum:
                self.data["prev"]["cal"] = [self.spectrum["a0"], self.spectrum["a1"], self.spectrum["a2"]]
        if now:
            await self.store.async_save(self.data)
        else:
            self.store.async_delay_save(lambda: self.data, 600)

    def _path(self, *parts: str) -> str:
        p = os.path.join(self.dir, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def _safe_serial(self) -> str:
        return re.sub(r"[^A-Za-z0-9_-]", "_", self.serial or "radiacode")

    def _write_json_gz(self, rel: tuple, obj) -> None:
        path = self._path(*rel)
        tmp = path + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(obj, f, separators=(",", ":"))
        os.replace(tmp, path)

    def _read_json_gz(self, rel: tuple):
        path = os.path.join(self.dir, *rel)
        if not os.path.exists(path):
            return None
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)

    def _delete(self, rel: tuple) -> None:
        path = os.path.join(self.dir, *rel)
        if os.path.exists(path):
            os.remove(path)

    def _day_file(self, ts: float) -> str:
        day = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
        return self._path("spectrogram", self._safe_serial(), f"{day}.jsonl.gz")

    def _append_row(self, t_end: float, dt: float, counts: np.ndarray, in_bg: bool, meas: str | None) -> None:
        c = [int(round(x)) for x in counts]
        while c and c[-1] == 0:
            c.pop()
        line = json.dumps({"t": round(t_end, 1), "dt": round(dt, 2), "c": c, "b": int(in_bg), "m": meas},
                          separators=(",", ":")) + "\n"
        with gzip.open(self._day_file(t_end), "at", encoding="utf-8") as f:
            f.write(line)

    def _read_rows(self, t_from: float, t_to: float) -> list[dict]:
        out = []
        d = datetime.fromtimestamp(t_from).date()
        end = datetime.fromtimestamp(t_to).date()
        folder = os.path.join(self.dir, "spectrogram", self._safe_serial())
        while d <= end:
            path = os.path.join(folder, f"{d.isoformat()}.jsonl.gz")
            if os.path.exists(path):
                try:
                    with gzip.open(path, "rt", encoding="utf-8") as f:
                        for ln in f:
                            try:
                                r = json.loads(ln)
                            except ValueError:
                                continue
                            if t_from <= r["t"] <= t_to:
                                out.append(r)
                except (OSError, EOFError) as err:
                    _LOGGER.debug("Spectrogram file %s is incomplete: %s", path, err)
            d += timedelta(days=1)
        out.sort(key=lambda r: r["t"])
        return out

    def _load_recent_rows(self) -> None:
        now = time.time()
        n = len(self._prev[0]) if self._prev else 1024
        for r in self._read_rows(now - self._keep_s, now):
            c = np.zeros(n)
            c[: len(r["c"])] = r["c"][:n]
            self.rows.append((r["t"], r["dt"], c, bool(r.get("b")), r.get("m")))

    async def _housekeeping(self, _now=None) -> None:
        def clean():
            folder = os.path.join(self.dir, "spectrogram", self._safe_serial())
            if not os.path.isdir(folder):
                return
            limit = (datetime.now() - timedelta(days=self.retention)).strftime("%Y-%m-%d")
            for fn in os.listdir(folder):
                if fn.endswith(".jsonl.gz") and fn[:10] < limit:
                    os.remove(os.path.join(folder, fn))
        await self.hass.async_add_executor_job(clean)

    async def refresh_from_device(self) -> bool:
        c = self.coordinator
        if c is None or c.user_disconnected:
            return False
        sp = None
        for attempt in range(2):
            try:
                sp = await c.async_get_spectrum(accumulated=False)
                break
            except (UpdateFailed, HomeAssistantError, ValueError) as err:
                if attempt == 0:
                    await asyncio.sleep(3)
                    continue
                msg = str(err).lower()
                why = ("why.incomplete" if "incomplete" in msg else
                       "why.unreachable" if any(w in msg for w in ("not connected", "unavailable", "no connection",
                                                                    "not found", "timeout", "timed out")) else
                       "why.no_answer")
                _LOGGER.debug("Direct spectrum query failed: %s", err)
                self.last_error = T("err.refresh", why=T(why))
                self.last_error_at = _iso(time.time())
                return False
        if sp is None or sp.truncated or not sp.counts:
            return False
        self.last_error = None
        self._last_spec = sp
        await self._ingest(list(sp.counts), sp.duration_s, sp.a0, sp.a1, sp.a2, time.time(), len(sp.counts))
        return True

    async def _ingest(self, channels, duration, a0, a1, a2, acquired, count=None) -> None:
        if not channels or duration is None or a1 in (None, 0):
            return
        n = int(count or len(channels))
        counts = np.zeros(max(n, len(channels)))
        counts[: len(channels)] = np.asarray(channels, float)
        duration = float(duration)
        key = (round(duration, 1), float(counts.sum()))
        if key == self._last_key:
            return
        self._last_key = key
        async with self._lock:
            t_end = _ts(acquired)
            if self._prev is not None and t_end <= self._prev_t:
                if self.spectrum is None and len(self._prev[0]) == len(counts):
                    self.spectrum = {"counts": self._prev[0].copy(), "duration": self._prev[1], "a0": float(a0 or 0),
                                     "a1": float(a1), "a2": float(a2 or 0), "t": self._prev_t}
                    self._schedule_initial_longterm()
                    self._notify()
                elif self.longterm is None and self.spectrum is not None:
                    self._schedule_initial_longterm()
                return
            self.spectrum = {"counts": counts, "duration": duration, "a0": float(a0 or 0), "a1": float(a1),
                             "a2": float(a2 or 0), "t": t_end}
            self.last_error = None
            self._record_temperature(t_end)
            meas = self.data.get("active_measurement")
            row = None
            if self._prev is not None and len(self._prev[0]) == len(counts):
                dc, dd = counts - self._prev[0], duration - self._prev[1]
                if dd < 0 or dc.min() < -0.5:
                    await self._on_reset()
                elif dd > 0:
                    row = (dc, dd)
            self._prev_t_before = self._prev_t
            self._prev = (counts, duration)
            self._prev_t = t_end
            meas = self.data.get("active_measurement")
            if self.data.get("background") is None and duration >= MIN_BG_S:
                self.data["background"] = {"counts": [int(round(x)) for x in counts], "duration": duration,
                                           "since": _iso(time.time() - duration), "t0": time.time(), "mode": "auto"}
            if row is not None:
                dc, dd = row
                gap = dd > GAP_S or (t_end - self._prev_t_before) > GAP_S + 60
                in_bg = meas is None and not self.artificial["on"] and not gap
                while self.rows and self.rows[-1][0] >= t_end:
                    self.rows.pop()
                self.rows.append((t_end, dd, dc, in_bg, meas["id"] if meas else ("gap" if gap else None)))
                while self.rows and self.rows[0][0] < t_end - self._keep_s:
                    self.rows.popleft()
                if in_bg:
                    for key in ("background", "background_prev"):
                        bg = self.data.get(key)
                        if bg and bg.get("mode", "auto") != "fixed" and len(bg["counts"]) == len(dc):
                            bg["counts"] = [int(round(x)) for x in np.asarray(bg["counts"]) + dc]
                            bg["duration"] = float(bg["duration"]) + dd
                await self.hass.async_add_executor_job(self._append_row, t_end, dd, dc, in_bg,
                                                       meas["id"] if meas else ("gap" if gap else None))
            if meas:
                await self._update_measurement()
            elif row is not None:
                await self._run_live()
                await self._update_radon()
            if row is not None and t_end - self._last_health >= HEALTH_EVERY:
                await self._update_health(t_end)
            if time.time() - self._last_longterm >= self.interval or self.longterm is None:
                await self._run_longterm()
            await self._save()
        self._notify()

    async def _on_reset(self) -> None:
        _LOGGER.info("Radiacode spectrum was reset on the device")
        meas = self.data.get("active_measurement")
        if meas:
            meas["status"] = "abgebrochen"
            meas["error"] = T("meas.reset")
            await self._finish_measurement(meas)

    def _cal(self) -> tuple[float | None, float | None]:
        c = self.data["calibrations"].get(self.serial)
        return (c["gain"], c["low"]) if c else (None, None)

    @staticmethod
    def _bg_min(bg: dict | None) -> float:
        return MIN_SET_BG_S if bg and bg.get("source") else MIN_BG_S

    @staticmethod
    def _bg_t0(bg: dict) -> float:
        if bg.get("t0"):
            return float(bg["t0"])
        try:
            return datetime.fromisoformat(bg["since"]).timestamp()
        except (KeyError, TypeError, ValueError):
            return 0.0

    def _bg_spectrum(self, exclude: np.ndarray | None = None, exclude_dt: float = 0.0) -> Spectrum | None:
        bg = self.data.get("background")
        sp = self.spectrum
        if not bg or not sp or float(bg["duration"]) - exclude_dt < self._bg_min(bg):
            return None
        c = np.asarray(bg["counts"], float)
        if exclude is not None:
            c = c - exclude
        return Spectrum.from_lists(list(np.maximum(c, 0)), float(bg["duration"]) - exclude_dt,
                                   sp["a0"], sp["a1"], sp["a2"])

    async def _run_longterm(self) -> None:
        sp = self.spectrum
        if not sp:
            return
        self._last_longterm = time.time()
        spec = Spectrum.from_lists(list(sp["counts"]), sp["duration"], sp["a0"], sp["a1"], sp["a2"])
        res = await self.hass.async_add_executor_job(self.analyzer.analyze, spec)
        d = res.as_dict(with_arrays=True)
        d["updated"] = _iso(time.time())
        if res.ok and res.cal_source == "Bezugslinien":
            self.data["calibrations"][self.serial] = {"gain": res.gain, "low": res.low, "updated": d["updated"],
                                                     "basis_hours": res.basis_hours}
        elif res.ok:
            g, l = self._cal()
            if g is not None:
                res = await self.hass.async_add_executor_job(self.analyzer.analyze, spec, g, l)
                d = res.as_dict(with_arrays=True)
                d["updated"] = _iso(time.time())
        self.longterm = d

    async def _run_live(self) -> None:
        now = self.spectrum["t"] if self.spectrum else time.time()
        win = [r for r in self.rows if now - self.live_window < r[0] <= now and not r[4]]
        dt = sum(r[1] for r in win)
        if dt < MIN_LIVE_S:
            return
        c = np.sum([r[2] for r in win], axis=0)
        act = self.data.get("background") or {}
        t0 = self._bg_t0(act) if act else 0.0
        added = [r for r in win if r[3] and act.get("mode", "auto") != "fixed" and r[0] > t0]
        in_bg = np.sum([r[2] for r in added], axis=0) if added else None
        in_bg_dt = sum(r[1] for r in added)
        bg = self._bg_spectrum(in_bg, in_bg_dt)
        if bg is None:
            self.live = {"ok": False, "summary": T("live.collecting"), "updated": _iso(time.time()),
                         "window_s": dt, "waiting_for_background": True}
            return
        sp = self.spectrum
        sample = Spectrum.from_lists(list(c), dt, sp["a0"], sp["a1"], sp["a2"])
        g, l = self._cal()
        res = await self.hass.async_add_executor_job(
            lambda: self.analyzer.analyze_difference(sample, bg, gain=g or 1.0, low=l or 1.0))
        d = res.as_dict()
        d.update({"updated": _iso(time.time()), "window_s": dt})
        self.live = d
        self._update_artificial(d, T("src.live"))

    def _update_artificial(self, res: dict, source: dict) -> None:
        arts = [n for n in res.get("nuclides", []) if n.get("group") != "natürlich"]
        a = self.artificial
        if arts:
            a["hits"] += 1
            a["misses"] = 0
        else:
            a["misses"] += 1
            a["hits"] = 0
        strong = any((n.get("fit_sigma") or 0) >= 7 for n in arts)
        if not a["on"] and arts and (strong or a["hits"] >= 2):
            a.update(on=True, since=_iso(time.time()), names=[_nm(n) for n in arts], source=source)
        elif a["on"] and arts:
            a["names"] = [_nm(n) for n in arts]
        elif a["on"] and a["misses"] >= 2:
            a.update(on=False, names=[], source="")

    async def start_measurement(self, name: str | None = None, duration_s: float | None = None,
                                mass_g: float | None = None, geometry_id: str | None = None,
                                calibrate: dict | None = None) -> dict:
        if self.data.get("active_measurement"):
            raise LocalizedError("err.meas_running")
        geo = None
        if geometry_id:
            geo = self._geometry(geometry_id)
            if geo is None:
                raise LocalizedError("err.no_geometry")
        if calibrate and not (float(calibrate.get("mass_g") or 0) > 0 and 0 < float(calibrate.get("k_pct") or 0) <= 100):
            raise LocalizedError("err.cal_input")
        fresh = await self.refresh_from_device()
        sp = self.spectrum
        if not sp or (not fresh and time.time() - sp["t"] > 600):
            raise LocalizedError("err.no_device")
        bg = self.data.get("background")
        if not bg or float(bg["duration"]) < self._bg_min(bg):
            raise LocalizedError("err.bg_short")
        now = time.time()
        default = T("meas.cal_default_name" if calibrate else "meas.default_name", date=_now_txt())
        meas = {"id": uuid.uuid4().hex[:12], "name": name or default,
                "started": _iso(now), "start_ts": now, "start_counts": [int(round(x)) for x in sp["counts"]],
                "start_duration": sp["duration"], "target_s": float(duration_s) if duration_s else None,
                "bg_counts": list(bg["counts"]), "bg_duration": float(bg["duration"]),
                "status": "läuft", "elapsed": 0.0, "result": None, "bg_info": self._bg_info(bg),
                "mass_g": float(mass_g) if mass_g and not calibrate else None,
                "geometry_id": geo["id"] if geo and not calibrate else None,
                "calibrate": {"mass_g": float(calibrate["mass_g"]), "k_pct": float(calibrate["k_pct"])} if calibrate else None}
        self.data["active_measurement"] = meas
        await self._save(now=True)
        self._start_polling()
        self._notify()
        return self._meas_public(meas)

    def _start_polling(self) -> None:
        if self._poll_task and not self._poll_task.done():
            return

        async def poll():
            while self.data.get("active_measurement"):
                await asyncio.sleep(MEASURE_POLL)
                if self.data.get("active_measurement"):
                    await self.refresh_from_device()
        self._poll_task = self.entry.async_create_background_task(self.hass, poll(), f"{DOMAIN}_measurement")

    async def _update_measurement(self) -> None:
        meas = self.data.get("active_measurement")
        sp = self.spectrum
        if not meas or not sp:
            return
        sample = sp["counts"] - np.asarray(meas["start_counts"])
        sd = sp["duration"] - float(meas["start_duration"])
        if sd <= 0:
            return
        if sample.min() < -0.5:
            meas["status"] = "abgebrochen"
            meas["error"] = T("meas.reset")
            await self._finish_measurement(meas)
            return
        smp = Spectrum.from_lists(list(sample), sd, sp["a0"], sp["a1"], sp["a2"])
        bg = Spectrum.from_lists(meas["bg_counts"], meas["bg_duration"], sp["a0"], sp["a1"], sp["a2"])
        g, l = self._cal()
        res = await self.hass.async_add_executor_job(
            lambda: self.analyzer.analyze_difference(smp, bg, gain=g or 1.0, low=l or 1.0))
        meas["elapsed"] = sd
        meas["result"] = res.as_dict()
        meas["sample_counts"] = [int(round(x)) for x in sample]
        meas["activity"] = self._activity_for(meas, sample, sd, meas["bg_counts"], meas["bg_duration"])
        if meas.get("target_s") and sd >= meas["target_s"]:
            meas["status"] = "fertig"
            await self._finish_measurement(meas)

    async def stop_measurement(self) -> dict:
        meas = self.data.get("active_measurement")
        if not meas:
            raise LocalizedError("err.no_meas")
        await self.refresh_from_device()
        async with self._lock:
            if self.data.get("active_measurement") is None:
                done = next((m for m in self.data["measurements"] if m["id"] == meas["id"]), None)
                if done:
                    return done
            meas = self.data.get("active_measurement") or meas
            if meas.get("status") == "läuft":
                meas["status"] = "fertig"
            return await self._finish_measurement(meas)

    async def cancel_measurement(self) -> None:
        async with self._lock:
            if self.data.get("active_measurement"):
                self.data["active_measurement"] = None
                await self._save(now=True)
                self._notify()

    async def _finish_measurement(self, meas: dict) -> dict:
        self.data["active_measurement"] = None
        meas["ended"] = _iso(time.time())
        res = meas.get("result") or {}
        if meas.get("sample_counts") and meas.get("elapsed"):
            sample = np.asarray(meas["sample_counts"], float)
            meas["activity"] = self._activity_for(meas, sample, meas["elapsed"], meas["bg_counts"], meas["bg_duration"])
            if meas.get("calibrate") and meas["status"] != "abgebrochen":
                meas["calibration"] = self._calibrate_from(meas, sample)
        sp = self.spectrum
        g, l = self._cal()
        full = {k: v for k, v in meas.items() if k not in ("start_counts",)}
        if sp:
            full["energies"] = [round(float(x), 2) for x in
                                self.analyzer.apply_cal(Spectrum.from_lists(list(sp["counts"]), 1, sp["a0"], sp["a1"],
                                                                            sp["a2"]).energies(), g or 1.0, l or 1.0)]
        await self.hass.async_add_executor_job(self._write_json_gz, ("measurements", f"{meas['id']}.json.gz"), full)
        entry = {"id": meas["id"], "name": meas["name"], "started": meas["started"], "ended": meas["ended"],
                 "duration": meas.get("elapsed", 0), "status": meas["status"], "error": meas.get("error"),
                 "summary": res.get("summary", ""), "category": res.get("category", "keine"),
                 "nuclides": [_nm(n) for n in res.get("nuclides", [])],
                 "activity": self._activity_short(meas.get("activity")),
                 "calibration": (meas.get("calibration") or {}).get("ok")}
        self.data["measurements"].insert(0, entry)
        await self._save(now=True)
        self.hass.bus.async_fire(f"{DOMAIN}_measurement_finished",
                                 {**{k: pick(v) for k, v in entry.items()}, "device": self.device_name})
        self._notify()
        return entry

    def _meas_public(self, meas: dict | None) -> dict | None:
        if not meas:
            return None
        return {k: v for k, v in meas.items() if k not in ("start_counts", "bg_counts")}

    async def get_measurement(self, mid: str) -> dict | None:
        act = self.data.get("active_measurement")
        if act and act["id"] == mid:
            return self._meas_public(act)
        if not _ID.fullmatch(mid or ""):
            return None
        obj = await self.hass.async_add_executor_job(self._read_json_gz, ("measurements", f"{mid}.json.gz"))
        if obj:
            obj.pop("bg_counts", None)
        return obj

    async def delete_measurement(self, mid: str) -> None:
        if not _ID.fullmatch(mid or ""):
            raise LocalizedError("err.meas_not_found")
        self.data["measurements"] = [m for m in self.data["measurements"] if m["id"] != mid]
        await self.hass.async_add_executor_job(self._delete, ("measurements", f"{mid}.json.gz"))
        await self._save(now=True)
        self._notify()

    def _own(self) -> dict:
        sp = self.spectrum or {}
        g, l = self._cal()
        return {"serial": self.serial, "model": self.model, "a0": sp.get("a0"), "a1": sp.get("a1"),
                "a2": sp.get("a2"), "gain": g or 1.0, "low": l or 1.0}

    async def import_file(self, filename: str, data: bytes, auto: bool = False) -> dict:
        res = await self.hass.async_add_executor_job(processing.analyze_import, self.db, filename, data,
                                                     dict(self.data["calibrations"]), self._own())
        iid = uuid.uuid4().hex[:12]
        res.update({"id": iid, "created": _iso(time.time())})
        await self.hass.async_add_executor_job(self._write_json_gz, ("imports", f"{iid}.json.gz"), res)
        entry = {"id": iid, "name": filename, "created": res["created"], "category": res["category"],
                 "summary": res["summary"], "kinds": res["kinds"]}
        if auto:
            entry["auto"] = True
        self.data["imports"].insert(0, entry)
        await self._save(now=True)
        self.hass.bus.async_fire(f"{DOMAIN}_import_finished",
                                 {"id": iid, "name": filename, "summary": pick(res["summary"]),
                                  "category": res["category"], "auto": auto, "device": self.device_name})
        self._notify()
        return entry

    async def get_import(self, iid: str) -> dict | None:
        if not _ID.fullmatch(iid or ""):
            return None
        return await self.hass.async_add_executor_job(self._read_json_gz, ("imports", f"{iid}.json.gz"))

    async def delete_import(self, iid: str) -> None:
        if not _ID.fullmatch(iid or ""):
            raise LocalizedError("err.import_not_found")
        self.data["imports"] = [m for m in self.data["imports"] if m["id"] != iid]
        await self.hass.async_add_executor_job(self._delete, ("imports", f"{iid}.json.gz"))
        await self._save(now=True)
        self._notify()

    def current_spectrum(self) -> dict | None:
        sp = self.spectrum
        if not sp:
            return None
        g, l = self._cal()
        spec = Spectrum.from_lists(list(sp["counts"]), sp["duration"], sp["a0"], sp["a1"], sp["a2"])
        e = self.analyzer.apply_cal(spec.energies(), g or 1.0, l or 1.0)
        out = {"counts": [int(x) for x in spec.counts], "energies": [round(float(x), 2) for x in e],
               "duration": sp["duration"], "updated": _iso(sp["t"]), "gain": g, "low": l}
        if self.longterm and self.longterm.get("background"):
            out["continuum"] = self.longterm["background"]
        bg = self.data.get("background")
        if bg:
            out["background"] = {"counts": [round(x) for x in bg["counts"][:len(spec.counts)]],
                                 "duration": bg["duration"], "since": bg.get("since")}
        return out

    def _spectrogram_bins(self, t_from: float, t_to: float, n: int) -> dict:
        nb = processing.MAX_ROWS
        width = max((t_to - t_from) / nb, 1.0)
        sums: dict[int, list] = {}
        d = datetime.fromtimestamp(t_from).date()
        end = datetime.fromtimestamp(t_to).date()
        folder = os.path.join(self.dir, "spectrogram", self._safe_serial())
        while d <= end:
            path = os.path.join(folder, f"{d.isoformat()}.jsonl.gz")
            if os.path.exists(path):
                try:
                    with gzip.open(path, "rt", encoding="utf-8") as f:
                        for ln in f:
                            try:
                                r = json.loads(ln)
                            except ValueError:
                                continue
                            t = r["t"]
                            if not (t_from <= t <= t_to) or r.get("m") == "gap":
                                continue
                            k = min(nb - 1, int((t - t_from) / width))
                            c = r["c"][: n - 1]
                            slot = sums.get(k)
                            if slot is None:
                                slot = sums[k] = [np.zeros(n - 1), 0.0, t, None, True]
                            slot[0][: len(c)] += c
                            slot[1] += r["dt"]
                            slot[2] = max(slot[2], t)
                            if r.get("m"):
                                slot[3] = r["m"]
                            if not r.get("b", 1):
                                slot[4] = False
                except (OSError, EOFError) as err:
                    _LOGGER.debug("Spectrogram file %s is incomplete: %s", path, err)
            d += timedelta(days=1)
        keys = sorted(sums)
        f = max(1, (n - 1) // processing.DISPLAY_BINS)
        rows, dts, ts, meas, clean = [], [], [], [], []
        for k in keys:
            c, dt, t, m, ok = sums[k]
            c = c[: ((n - 1) // f) * f].reshape(-1, f).sum(axis=1)
            rows.append([round(float(v) / dt, 4) if dt > 0 else 0 for v in c])
            dts.append(dt); ts.append(_iso(t)); meas.append(m); clean.append(ok)
        return {"rows": rows, "dt": dts, "t": ts, "meas": meas, "clean": clean, "merge": f}

    async def spectrogram(self, hours: float) -> dict:
        now = time.time()
        n = len(self._prev[0]) if self._prev else 1024
        m = await self.hass.async_add_executor_job(self._spectrogram_bins, now - hours * 3600, now, n)
        f = m["merge"]
        bg = self.data.get("background")
        if bg and float(bg["duration"]) > 0:
            ref = np.asarray(bg["counts"][: n - 1], float) / float(bg["duration"])
            ref = ref[: (len(ref) // f) * f].reshape(-1, f).sum(axis=1)
            m["ref"] = [round(float(x), 6) for x in ref]
        sp = self.spectrum
        if sp:
            g, l = self._cal()
            e = self.analyzer.apply_cal(Spectrum(np.zeros(n - 1), 1, sp["a0"], sp["a1"], sp["a2"]).energies(),
                                        g or 1.0, l or 1.0)
            m["energies"] = [round(float(e[i * f:(i + 1) * f].mean()), 1) for i in range(len(e) // f)]
            if bg and float(bg["duration"]) > 0 and m["rows"]:
                m["radon"] = await self.hass.async_add_executor_job(self._radon_series, m, bg, f, n)
        m["hours"] = hours
        return m

    def _radon_series(self, m: dict, bg: dict, f: int, n: int) -> list:
        e = np.asarray(m["energies"], float)
        k = len(e)
        bgc = np.asarray(bg["counts"][: n - 1], float)
        bgc = bgc[: (len(bgc) // f) * f].reshape(-1, f).sum(axis=1)[:k]
        ts = np.asarray([_ts(x) for x in m["t"]], float)
        ok = np.asarray([not x and c for x, c in zip(m["meas"], m.get("clean") or [True] * len(m["meas"]), strict=True)],
                        bool)
        dts = np.asarray(m["dt"], float) * ok
        cnt = np.asarray([r[:k] for r in m["rows"]], float) * dts[:, None]
        cum = np.vstack([np.zeros(k), np.cumsum(cnt, axis=0)])
        cdt = np.concatenate([[0.0], np.cumsum(dts)])
        out: list = []
        fb = quant.progeny_fit(bgc, e, self.analyzer.fwhm, self.analyzer.eff, self._rn_lines)
        bad = np.concatenate([[0], np.cumsum(~ok)])
        for i in range(len(ts)):
            j = int(np.searchsorted(ts, ts[i] - RADON_WINDOW, side="right"))
            dt = float(cdt[i + 1] - cdt[j])
            dirty = any(m["meas"][x] is None and not ok[x] for x in range(j, i + 1)) if bad[i + 1] - bad[j] else False
            if not ok[i] or dirty or dt < RADON_MIN or fb is None:
                out.append(None)
                continue
            fo = quant.progeny_fit(cum[i + 1] - cum[j], e, self.analyzer.fwhm, self.analyzer.eff, self._rn_lines)
            r = quant.radon_ratio(fo, dt, fb, float(bg["duration"]))
            out.append(round(max(r["index"], 0.0) * 100, 1) if r else None)
        return out

    def state(self) -> dict:
        bg = self.data.get("background")
        return {"device": self.device_name, "serial": self.serial, "model": self.model,
                "address": self.address, "connected": not self.data.get("disconnected", False),
                "device_id": self._device_id(),
                "longterm": {k: v for k, v in (self.longterm or {}).items() if k != "background"} or None,
                "live": self.live, "artificial": {k: v for k, v in self.artificial.items() if k in ("on", "since", "names", "source")},
                "measurement": self._meas_public(self.data.get("active_measurement")),
                "measurements": self.data["measurements"][:200], "imports": self.data["imports"][:200],
                "calibration": self.data["calibrations"].get(self.serial),
                "background": self._bg_public(bg),
                "background_prev": self._bg_public(self.data.get("background_prev")),
                "spectrum_updated": _iso(self.spectrum["t"]) if self.spectrum else None,
                "live_window_min": self.live_window // 60, "last_error": self.last_error,
                "last_error_at": self.last_error_at,
                "db": {"nuclides": len(self.db.nuclides), "lines": self.db.line_count, "source": self.db.source},
                "geometries": self.data.get("geometries", []), "radon": self.radon, "radon_high": self.radon_high,
                "rain_entity": self.rain_entity, "health": self.health_summary(),
                "import_folder": {"path": self.import_folder or None, **self.scan}}

    def _device_id(self) -> str | None:
        dev = find_device(self.hass, (DOMAIN, self.address), self.entry.entry_id)
        return dev.id if dev else None

    def _bg_public(self, bg: dict | None) -> dict | None:
        if not bg:
            return None
        src = bg.get("source") or {}
        return {"hours": round(float(bg["duration"]) / 3600, 1), "since": bg.get("since"),
                "mode": bg.get("mode", "auto"), "min_hours": self._bg_min(bg) / 3600,
                "source": {k: src.get(k) for k in ("kind", "id", "name", "hours")} if src else None}

    async def _activate_background(self, new: dict, summary: dict) -> None:
        if self.data.get("active_measurement"):
            raise LocalizedError("err.bg_during_meas")
        cur = self.data.get("background")
        if cur and float(cur.get("duration") or 0) > 0:
            if not (cur.get("mode") == "fixed" and cur.get("source") and self.data.get("background_prev")):
                self.data["background_prev"] = cur
        self.data["background"] = new
        self.artificial.update(on=False, names=[], source="", hits=0, misses=0)
        self.live = {"ok": False, "summary": summary, "updated": _iso(time.time())}
        if self.spectrum:
            await self._run_live()
        await self._save(now=True)
        self._notify()

    async def reset_background(self) -> None:
        n = len(self._prev[0]) if self._prev else 1024
        now = time.time()
        await self._activate_background({"counts": [0] * n, "duration": 0.0, "since": _iso(now), "t0": now,
                                         "mode": "auto"}, T("live.restarted"))

    async def restore_previous_background(self) -> None:
        prev = self.data.get("background_prev")
        if not prev:
            raise LocalizedError("err.no_prev")
        if self.data.get("active_measurement"):
            raise LocalizedError("err.bg_during_meas")
        cur = self.data.get("background")
        self.data["background"] = prev
        self.data["background_prev"] = cur if cur and float(cur.get("duration") or 0) > 0 else None
        self.artificial.update(on=False, names=[], source="", hits=0, misses=0)
        self.live = {"ok": False, "summary": T("live.prev_restored"), "updated": _iso(time.time())}
        if self.spectrum:
            await self._run_live()
        await self._save(now=True)
        self._notify()

    def _own_energies(self, n: int) -> np.ndarray:
        sp = self.spectrum
        if not sp:
            raise LocalizedError("err.no_scale")
        g, l = self._cal()
        e = Spectrum(np.zeros(n), 1, sp["a0"], sp["a1"], sp["a2"]).energies()
        return np.asarray(self.analyzer.apply_cal(e, g or 1.0, l or 1.0), float)

    async def _load_saved_spectrum(self, kind: str, sid: str, item: int, part: str) -> dict:
        if kind == "measurement":
            m = await self.get_measurement(sid)
            if not m or m.get("status") == "läuft":
                raise LocalizedError("err.meas_not_done")
            if not m.get("sample_counts") or not m.get("elapsed"):
                raise LocalizedError("err.meas_no_spectrum")
            return {"counts": m["sample_counts"], "energies": m.get("energies"), "duration": float(m["elapsed"]),
                    "serial": self.serial, "model": self.model,
                    "name": (m["name"] if isinstance(m["name"], dict) else same(m["name"])) if m.get("name")
                    else T("name.measurement")}
        if kind == "import":
            im = await self.get_import(sid)
            if not im:
                raise LocalizedError("err.saved_not_found")
            items = im.get("items") or []
            if not 0 <= item < len(items):
                raise LocalizedError("err.spectrum_not_found")
            it = items[item]
            sp = it.get("background") if part == "background" else it.get("spectrum")
            if not sp or not sp.get("counts"):
                raise LocalizedError("err.entry_no_spectrum")
            base = im.get("name")
            name = pick(base, "de") if isinstance(base, dict) else base
            parts = [(base if isinstance(base, dict) else same(base)) if base else T("name.spectrum")]
            if it.get("name") and it.get("name") != name:
                parts.append(f" – {it['name']}")
            if part == "background":
                parts.append(T("name.included_bg"))
            name = cat(*parts)
            return {"counts": sp["counts"], "energies": sp.get("energies"), "duration": float(sp.get("duration") or 0),
                    "serial": it.get("serial") or "", "model": it.get("model"), "name": name,
                    "cal": it.get("cal") if part == "spectrum" else None}
        raise LocalizedError("err.unknown_source")

    def _to_own(self, kind: str, src: dict) -> tuple[np.ndarray, dict | None]:
        n_full = len(self._prev[0]) if self._prev else 1024
        n = n_full - 1
        counts = np.asarray(src["counts"], float)
        if len(counts) == n_full:
            counts = counts[:-1]
        e_src = np.asarray(src["energies"], float) if src.get("energies") else None
        sp = self.spectrum or {}
        same_cal = (kind == "measurement" or (bool(src.get("cal")) and bool(sp) and src.get("serial") == self.serial and
                    np.allclose(src["cal"], [sp.get("a0"), sp.get("a1"), sp.get("a2")], rtol=1e-6, atol=1e-9)))
        if same_cal and len(counts) == n:
            return counts, None
        if e_src is not None and len(e_src) == len(counts):
            return processing.rebin_counts(counts, e_src, self._own_energies(n))
        if len(counts) == n:
            return counts, None
        raise LocalizedError("err.unknown_scale")

    async def set_background(self, kind: str, sid: str, item: int = 0, part: str = "spectrum",
                             mode: str = "fixed") -> dict:
        src = await self._load_saved_spectrum(kind, sid, item, part)
        if src["duration"] < MIN_SET_BG_S:
            raise LocalizedError("err.too_short")
        if src.get("model") and self.model and src["model"] != self.model:
            raise LocalizedError("err.other_model", m=src["model"], own=self.model)
        out, note = self._to_own(kind, src)
        out = np.append(out, 0.0)
        now = time.time()
        other = bool(src.get("serial")) and src["serial"] != self.serial
        new = {"counts": [int(round(x)) for x in out], "duration": src["duration"], "since": _iso(now), "t0": now,
               "mode": "fixed" if mode == "fixed" else "auto",
               "source": {"kind": kind, "id": sid, "item": item, "part": part, "name": src["name"],
                          "hours": round(src["duration"] / 3600, 2), "serial": src.get("serial") or None}}
        await self._activate_background(new, T("live.new_bg"))
        notes = [x for x in (note, T("note.other_device") if other else None) if x]
        return {"ok": True, "notes": notes, "background": self._bg_public(new)}

    async def save_spectrum(self, what: str = "device", name: str | None = None) -> dict:
        sp = self.spectrum
        if not sp:
            raise LocalizedError("err.no_spectrum")
        if what == "background":
            bg = self.data.get("background")
            if not bg or float(bg["duration"]) <= 0:
                raise LocalizedError("err.no_bg_yet")
            counts, duration = list(bg["counts"]), float(bg["duration"])
            kind = "background"
            start = bg.get("since")
        else:
            counts, duration = [int(x) for x in sp["counts"]], float(sp["duration"])
            kind = "device"
            start = _iso(sp["t"] - duration)
        hrs = duration / 3600
        htxt = {"de": f"{hrs:.1f}".replace(".", ","), "en": f"{hrs:.1f}"} if hrs < 10 else same(f"{hrs:.0f}")
        title = name or T(f"title.{kind}", date=_now_txt(), h=htxt)
        g, l = self._cal()
        spec = Spectrum.from_lists(counts, duration, sp["a0"], sp["a1"], sp["a2"])
        res = await self.hass.async_add_executor_job(self.analyzer.analyze, spec, g, l)
        rec_item = {"kind": "spectrum", "name": "", "serial": self.serial, "model": self.model, "start": start,
                    "duration": duration, "notes": [T(f"note.saved_{kind}")],
                    "result": res.as_dict(),
                    "spectrum": processing.display_spectrum(self.analyzer, spec, g or res.gain or 1.0, l or res.low or 1.0),
                    "category": res.category, "summary": res.summary,
                    "cal": [sp["a0"], sp["a1"], sp["a2"]]}
        iid = uuid.uuid4().hex[:12]
        rec = {"id": iid, "created": _iso(time.time()), "name": title, "category": res.category,
               "summary": res.summary, "items": [rec_item], "kinds": ["spectrum"], "saved": kind}
        await self.hass.async_add_executor_job(self._write_json_gz, ("imports", f"{iid}.json.gz"), rec)
        entry = {"id": iid, "name": title, "created": rec["created"], "category": res.category,
                 "summary": res.summary, "kinds": ["spectrum"], "saved": kind}
        self.data["imports"].insert(0, entry)
        await self._save(now=True)
        self._notify()
        return entry

    @staticmethod
    def _bg_info(bg: dict) -> dict:
        src = bg.get("source") or {}
        return {"mode": bg.get("mode", "auto") if src else "auto", "name": src.get("name"),
                "hours": round(float(bg.get("duration") or 0) / 3600, 2), "source": bool(src)}

    def _geometry(self, gid: str | None) -> dict | None:
        return next((g for g in self.data.get("geometries", []) if g["id"] == gid), None)

    def _e_true(self, n: int) -> np.ndarray:
        sp = self.spectrum
        g, l = self._cal()
        e = Spectrum(np.zeros(n), 1, sp["a0"], sp["a1"], sp["a2"]).energies()
        return np.asarray(self.analyzer.apply_cal(e, g or 1.0, l or 1.0), float)

    def _quant_inputs(self, sample: np.ndarray, sd: float, bg_counts, bg_dur: float):
        n = min(len(sample), len(bg_counts)) - 1
        smp = np.asarray(sample[:n], float)
        bg = np.asarray(bg_counts[:n], float)
        k = sd / float(bg_dur)
        e_dev = Spectrum(np.zeros(n), 1, self.spectrum["a0"], self.spectrum["a1"], self.spectrum["a2"]).energies()
        trans = self.analyzer._transmission(smp, bg * k, e_dev)
        kk = k * trans if trans is not None else k
        diff = smp - bg * kk
        var = np.maximum(smp, 1.0) + np.maximum(bg, 1.0) * k * kk
        return diff, var, self._e_true(n)

    def _activity_for(self, meas: dict, sample: np.ndarray, sd: float, bg_counts, bg_dur: float) -> dict | None:
        geo = self._geometry(meas.get("geometry_id"))
        mass = meas.get("mass_g")
        if not geo or not mass or not self.spectrum or sd <= 0 or not bg_dur:
            return None
        diff, var, e = self._quant_inputs(sample, sd, bg_counts, bg_dur)
        found = {n["key"] for n in ((meas.get("result") or {}).get("nuclides") or [])}
        act = quant.activities(diff, var, e, self.analyzer.fwhm, self.analyzer.eff, sd, mass, geo, found)
        for it in act["items"]:
            entry = self.db.library.get(it["key"])
            it["name"] = name_of(entry) if entry else same(it["key"])
        act["geometry"] = geo["name"]
        return act

    @staticmethod
    def _activity_short(act: dict | None) -> dict | None:
        if not act:
            return None
        cs = next((x for x in act["items"] if x["key"] == "Cs-137"), None)
        return {"mass_g": act["mass_g"], "radiocesium": act["radiocesium"],
                "radiocesium_sigma": act["radiocesium_sigma"], "radiocesium_detected": act["radiocesium_detected"],
                "radiocesium_mda": act["radiocesium_mda"], "cs137": cs["bq_kg"] if cs else None,
                "limit": act["limits"]["general"]}

    def _calibrate_from(self, meas: dict, sample: np.ndarray) -> dict:
        cal = meas["calibrate"]
        diff, var, e = self._quant_inputs(sample, meas["elapsed"], meas["bg_counts"], meas["bg_duration"])
        res = quant.calibrate(diff, var, e, self.analyzer.fwhm, meas["elapsed"], cal["mass_g"], cal["k_pct"])
        if not res["ok"]:
            return {"ok": False, "reason": T(res["reason"], z=res.get("z", 0.0))}
        gid = uuid.uuid4().hex[:12]
        geo = {"id": gid, "name": meas["name"], "eff_k40": res["eff_k40"], "rel_sigma": res["rel_sigma"],
               "created": _iso(time.time()), "mass_g": cal["mass_g"], "k_pct": cal["k_pct"],
               "duration": meas["elapsed"], "measurement_id": meas["id"], "activity_bq": res["activity_bq"]}
        self.data.setdefault("geometries", []).insert(0, geo)
        return {**res, "geometry_id": gid, "name": meas["name"]}

    async def recompute_activity(self, mid: str, mass_g: float, geometry_id: str) -> dict:
        if not _ID.fullmatch(mid or ""):
            raise LocalizedError("err.meas_not_found")
        obj = await self.hass.async_add_executor_job(self._read_json_gz, ("measurements", f"{mid}.json.gz"))
        if not obj:
            raise LocalizedError("err.meas_not_found")
        if not obj.get("sample_counts") or not obj.get("elapsed") or not obj.get("bg_counts"):
            raise LocalizedError("err.meas_no_spectrum")
        if self._geometry(geometry_id) is None:
            raise LocalizedError("err.no_geometry")
        if not self.spectrum:
            raise LocalizedError("err.no_scale")
        obj["mass_g"], obj["geometry_id"] = float(mass_g), geometry_id
        obj["activity"] = self._activity_for(obj, np.asarray(obj["sample_counts"], float), float(obj["elapsed"]),
                                             obj["bg_counts"], float(obj["bg_duration"]))
        await self.hass.async_add_executor_job(self._write_json_gz, ("measurements", f"{mid}.json.gz"), obj)
        for m in self.data["measurements"]:
            if m["id"] == mid:
                m["activity"] = self._activity_short(obj["activity"])
        await self._save(now=True)
        self._notify()
        return obj["activity"]

    async def delete_geometry(self, gid: str) -> None:
        self.data["geometries"] = [g for g in self.data.get("geometries", []) if g["id"] != gid]
        await self._save(now=True)
        self._notify()

    def _record_temperature(self, t: float) -> None:
        c = self.coordinator
        status = c.detector_temperature_status if c is not None else {}
        if not status.get("status"):
            return
        try:
            v = float(status.get("temperature_c"))
        except (TypeError, ValueError):
            v = None
        if v is not None and -40.0 < v < 85.0:
            self.temps.append((t, v))

    @staticmethod
    def _is_rain(new: State, old: State | None) -> bool:
        dom = new.entity_id.split(".")[0]
        if dom == "binary_sensor":
            return new.state == "on"
        if dom == "weather":
            return new.state in RAIN_STATES
        try:
            v = float(new.state)
        except (TypeError, ValueError):
            return False
        unit = str(new.attributes.get("unit_of_measurement") or "")
        if unit.endswith("/h"):
            return v > 0
        try:
            return old is not None and v > float(old.state)
        except (TypeError, ValueError):
            return False

    @callback
    def _on_rain(self, event: Event) -> None:
        new = event.data.get("new_state")
        if new is not None and self._is_rain(new, event.data.get("old_state")):
            self.last_rain = time.time()
            if self.radon_high["on"]:
                self.radon_high["after_rain"] = True
                self._notify()

    async def _update_radon(self) -> None:
        sp = self.spectrum
        act = self.data.get("background")
        if not sp or not act or self.artificial["on"]:
            return
        now = sp["t"]
        win = [r for r in self.rows if now - RADON_WINDOW < r[0] <= now and not r[4]]
        if any(not r[3] for r in win):
            return
        dt = sum(r[1] for r in win)
        if dt < RADON_MIN:
            return
        c = np.sum([r[2] for r in win], axis=0)
        t0 = self._bg_t0(act)
        added = [r for r in win if r[3] and act.get("mode", "auto") != "fixed" and r[0] > t0]
        ex = np.sum([r[2] for r in added], axis=0) if added else None
        bg = self._bg_spectrum(ex, sum(r[1] for r in added))
        if bg is None:
            return
        n = len(bg.counts)
        e = self._e_true(n)
        r = await self.hass.async_add_executor_job(quant.radon_index, np.asarray(c[:n], float), dt, bg.counts,
                                                   bg.duration, e, self.analyzer.fwhm, self.analyzer.eff,
                                                   self._rn_lines)
        if not r:
            return
        idx, sig = max(r["index"], 0.0) * 100, max(r["sigma"] * 100, 1e-6)
        self.radon = {"index": round(idx, 1), "sigma": round(sig, 1), "hours": round(dt / 3600, 2),
                      "updated": _iso(time.time())}
        h = self.radon_high
        z = (idx - 100) / sig
        if not h["on"] and idx >= 150 and z >= 3:
            rain = self.last_rain is not None and time.time() - self.last_rain <= 6 * 3600
            h.update(on=True, since=_iso(time.time()), after_rain=rain)
        elif h["on"] and (idx < 125 or z < 1.5):
            h.update(on=False, since=None, after_rain=False)

    async def _update_health(self, t_end: float) -> None:
        sp = self.spectrum
        g, _l = self._cal()
        if not sp or not g:
            self._last_health = t_end
            return
        win = [r for r in self.rows if t_end - HEALTH_WINDOW < r[0] <= t_end and not r[4]]
        dt = sum(r[1] for r in win)
        if dt < 0.66 * HEALTH_WINDOW or self.artificial["on"]:
            self._last_health = t_end - HEALTH_EVERY + 600
            return
        n = len(win[0][2]) - 1
        c = np.sum([r[2][:n] for r in win], axis=0)
        e_dev = Spectrum(np.zeros(n), 1, sp["a0"], sp["a1"], sp["a2"]).energies()
        fw = float(self.analyzer.fwhm(quant.K40_LINE)) / g
        p = await self.hass.async_add_executor_job(quant.k40_peak, c, e_dev, fw, quant.K40_LINE / g)
        self._last_health = t_end
        if not p or p["z"] < 6:
            return
        temps = [v for t, v in self.temps if t_end - HEALTH_WINDOW < t <= t_end]
        point = {"t": round(t_end), "drift": round((quant.K40_LINE / p["center"] / g - 1) * 100, 3),
                 "drift_sigma": round(p["center_sigma"] / p["center"] * 100, 3),
                 "fwhm": round(p["fwhm"] * g / quant.K40_LINE * 100, 3),
                 "temp": round(float(np.mean(temps)), 2) if temps else None, "z": round(p["z"], 1)}
        hist = self.data.setdefault("health", [])
        hist.append(point)
        limit = t_end - HEALTH_DAYS * 86400
        while hist and hist[0]["t"] < limit:
            hist.pop(0)

    def health_summary(self) -> dict:
        pts = self.data.get("health") or []
        now = time.time()
        model = round(float(self.analyzer.res662 * (662.0 / quant.K40_LINE) ** 0.5 * 100), 2)
        ref = self.data.get("health_ref")
        if ref is None and len(pts) >= HEALTH_REF_POINTS:
            ref = {"fwhm": round(float(np.median([p["fwhm"] for p in pts[:HEALTH_REF_POINTS]])), 2),
                   "since": _iso(pts[0]["t"])}
            self.data["health_ref"] = ref
        recent = [p for p in pts if now - p["t"] <= 48 * 3600]
        week = [p for p in pts if now - p["t"] <= 7 * 86400]
        out = {"status": "unknown", "resolution": None, "reference": ref["fwhm"] if ref else model,
               "reference_kind": "device" if ref else "model", "drift": None, "temp_coef": None,
               "temp_coef_sigma": None, "temperature": None, "updated": _iso(pts[-1]["t"]) if pts else None,
               "points": [[p["t"], p["drift"], p["fwhm"], p["temp"]] for p in week]}
        if not recent:
            return out
        fw = float(np.median([p["fwhm"] for p in recent[-24:]]))
        drift = float(np.median([p["drift"] for p in recent[-3:]]))
        tp, last_t = [], None
        for p in week:
            if p["temp"] is not None and (last_t is None or p["t"] - last_t >= HEALTH_WINDOW):
                tp.append((p["temp"], p["drift"]))
                last_t = p["t"]
        if len(tp) >= 12 and max(x for x, _ in tp) - min(x for x, _ in tp) >= 3:
            coef, cov = np.polyfit([x for x, _ in tp], [y for _, y in tp], 1, cov=True)
            out["temp_coef"] = round(float(coef[0]), 3)
            out["temp_coef_sigma"] = round(float(np.sqrt(max(cov[0][0], 0.0))), 3)
        limit = 1.2 * ref["fwhm"] if ref else 1.45 * model
        out.update(resolution=round(fw, 2), drift=round(drift, 2), temperature=recent[-1]["temp"],
                   status="resolution" if fw > limit else "drift" if abs(drift) > 2.0 else "ok")
        return out

    async def get_spectrum(self, source: str, ref_id: str | None = None, item: int = 0,
                           part: str = "spectrum") -> dict:
        sp = self.spectrum
        if not sp:
            raise LocalizedError("err.no_spectrum")
        n = len(self._prev[0]) - 1 if self._prev else 1023
        if source == "device":
            counts, dur, name, start = np.asarray(sp["counts"][:n], float), sp["duration"], T("cmp.device"), \
                _iso(sp["t"] - sp["duration"])
        elif source == "background":
            bg = self.data.get("background")
            if not bg or float(bg["duration"]) <= 0:
                raise LocalizedError("err.no_bg_yet")
            counts, dur, name, start = np.asarray(bg["counts"][:n], float), float(bg["duration"]), \
                T("cmp.background"), bg.get("since")
        else:
            src = await self._load_saved_spectrum(source, ref_id or "", item, part)
            counts, _note = self._to_own(source, src)
            dur, name, start = float(src["duration"]), src["name"], None
        return {"name": name, "counts": [int(round(x)) for x in counts], "energies":
                [round(float(x), 2) for x in self._own_energies(n)], "duration": dur, "start": start}

    async def export_spectrum(self, source: str, ref_id: str | None, item: int, part: str, fmt: str,
                              lang: str) -> tuple[str, bytes, str]:
        main = await self.get_spectrum(source, ref_id, item, part)
        parts = [{"name": pick(main["name"], lang) if isinstance(main["name"], dict) else main["name"],
                  "counts": main["counts"], "duration": main["duration"], "start": main["start"]}]
        if source == "measurement":
            obj = await self.hass.async_add_executor_job(self._read_json_gz, ("measurements", f"{ref_id}.json.gz"))
            if obj and obj.get("bg_counts"):
                parts.append({"name": pick(T("cmp.background"), lang), "counts": obj["bg_counts"][:len(main["counts"])],
                              "duration": float(obj["bg_duration"]), "background": True})
        elif source == "device" and self.data.get("background"):
            bg = await self.get_spectrum("background")
            parts.append({"name": pick(bg["name"], lang), "counts": bg["counts"], "duration": bg["duration"],
                          "start": bg["start"], "background": True})
        elif source == "import" and part == "spectrum":
            try:
                inc = await self.get_spectrum("import", ref_id, item, "background")
                parts.append({"name": pick(inc["name"], lang), "counts": inc["counts"], "duration": inc["duration"],
                              "background": True})
            except LocalizedError:
                pass
        name = export.safe_name(parts[0]["name"])
        if fmt == "csv":
            return f"{name}_{int(round(main['duration']))}s.csv", export.to_csv(parts[0], main["energies"]), "text/csv"
        return f"{name}.n42", export.to_n42(parts, self.model, self.serial, main["energies"]), "application/xml"

    async def build_report(self, mid: str, lang: str) -> tuple[str, bytes]:
        act_m = self.data.get("active_measurement")
        if act_m and act_m["id"] == mid:
            m = dict(act_m)
        elif _ID.fullmatch(mid or ""):
            m = await self.hass.async_add_executor_job(self._read_json_gz, ("measurements", f"{mid}.json.gz"))
        else:
            m = None
        if not m:
            raise LocalizedError("err.meas_not_found")
        if not m.get("sample_counts") or not m.get("elapsed"):
            raise LocalizedError("err.meas_no_spectrum")
        n = len(m["sample_counts"]) - 1
        energies = m.get("energies") or ([round(float(x), 2) for x in self._own_energies(n)] if self.spectrum else None)
        k = float(m["elapsed"]) / float(m["bg_duration"]) if m.get("bg_duration") else 0.0
        bi = m.get("bg_info") or {"mode": "auto", "hours": round(float(m.get("bg_duration") or 0) / 3600, 2)}
        hours = {"de": f"{bi['hours']:.1f}".replace(".", ","), "en": f"{bi['hours']:.1f}"}
        bg_txt = (T("rep.bg_fixed" if bi.get("mode") == "fixed" else "rep.bg_continued", name=bi.get("name") or "", h=hours)
                  if bi.get("source") else T("rep.bg_auto", h=hours))
        status_key = {"läuft": "state.running", "fertig": "state.finished", "abgebrochen": "state.cancelled"}
        ctx = {"name": m["name"], "device": " · ".join(x for x in (self.model, self.serial) if x),
               "started": m["started"], "ended": m.get("ended"), "elapsed": m["elapsed"],
               "status": T(status_key.get(m.get("status"), "state.finished")), "background": bg_txt,
               "result": m.get("result"), "activity": m.get("activity"), "calibration": m.get("calibration"),
               "calibrate": m.get("calibrate"),
               "error": m.get("error"), "energies": energies[:n] if energies else None,
               "sample": m["sample_counts"][:n],
               "expected": [round(x * k, 3) for x in m["bg_counts"][:n]] if m.get("bg_counts") and k else None,
               "version": VERSION, "created": _iso(time.time())}
        data = await self.hass.async_add_executor_job(report.build_report, ctx, lang)
        name = pick(m["name"], lang) if isinstance(m["name"], dict) else str(m["name"])
        prefix = pick(T("rep.file"), lang)
        return f"{export.safe_name(prefix + ' ' + name)}.pdf", data

    async def save_report(self, mid: str, lang: str) -> dict:
        fn, data = await self.build_report(mid, lang)
        dirs = self.hass.config.media_dirs or {}
        media = dirs.get("local") or next(iter(dirs.values()), None) or self.hass.config.path("media")
        key = "local" if dirs.get("local") else next(iter(dirs), "local")

        def write() -> str:
            folder = os.path.join(media, REPORT_DIR)
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, fn)
            with open(path, "wb") as f:
                f.write(data)
            return path
        path = await self.hass.async_add_executor_job(write)
        return {"filename": fn, "path": path, "media_content_id": f"media-source://media_source/{key}/{REPORT_DIR}/{fn}"}

    async def _scan_folder(self, _now=None) -> None:
        folder = self.import_folder
        if not folder or self._scanning:
            return
        self._scanning = True
        try:
            await self._scan_folder_once(folder)
        finally:
            self._scanning = False

    async def _scan_folder_once(self, folder: str) -> None:
        if not os.path.isabs(folder) or not self.hass.config.is_allowed_path(folder):
            self.scan["error"] = T("imp.folder_not_allowed", path=folder)
            return

        def listing() -> list[tuple[str, int, float]]:
            os.makedirs(folder, exist_ok=True)
            out = []
            for fn in sorted(os.listdir(folder)):
                path = os.path.join(folder, fn)
                if os.path.isfile(path) and fn.lower().endswith(IMPORT_SUFFIXES) and not fn.startswith("."):
                    st = os.stat(path)
                    out.append((fn, st.st_size, st.st_mtime))
            return out

        def read(fn: str) -> bytes:
            with open(os.path.join(folder, fn), "rb") as f:
                return f.read()
        try:
            files = await self.hass.async_add_executor_job(listing)
        except OSError as err:
            self.scan["error"] = T("imp.folder_error", err=str(err))
            return
        self.scan.update(last=_iso(time.time()), error=None)
        seen = self.data.setdefault("auto_imports", {})
        now = time.time()
        changed = False
        for fn, size, mtime in files:
            sig = [size, round(mtime)]
            if seen.get(fn) == sig or now - mtime < 20:
                continue
            seen[fn] = sig
            changed = True
            err = None
            if size > MAX_IMPORT_BYTES:
                err = T("imp.too_big")
            else:
                try:
                    await self.import_file(fn, await self.hass.async_add_executor_job(read, fn), auto=True)
                    self.scan["count"] += 1
                except (ImportError_, LocalizedError) as exc:
                    err = getattr(exc, "txt", None) or T("imp.unreadable")
                except OSError:
                    err = T("imp.unreadable")
                except Exception:
                    _LOGGER.exception("Automatic import of %s failed", fn)
                    err = T("imp.unreadable")
            if err:
                self.hass.bus.async_fire(f"{DOMAIN}_import_finished", {"id": None, "name": fn, "summary": None,
                                         "category": None, "auto": True, "error": pick(err), "device": self.device_name})
        if len(seen) > 1000:
            for k in list(seen)[: len(seen) - 1000]:
                seen.pop(k, None)
        if changed:
            await self._save(now=True)
            self._notify()

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry.entry_id))
