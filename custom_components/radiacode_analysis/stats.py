from __future__ import annotations

import math
from datetime import datetime, tzinfo

MAX_GAP = 120.0
HOURS_KEEP = 31 * 24
DAYS_KEEP = 400
BASE_DAYS = 30
BASE_MIN_HOURS = 24
FULL_HOUR = 1800.0
ESTIMATE_MIN_S = 24 * 3600.0
RADON_MIN_DT = 1800.0
RADON_PERIODS = {"24h": (86400.0, 6), "7d": (7 * 86400.0, 24), "30d": (30 * 86400.0, 72), "1y": (365 * 86400.0, 168)}
PROFILE_MIN = 3
EFFECT_MIN = (6, 24)
RAIN_BEFORE = 2 * 3600.0


def hour_start(t: float, tz: tzinfo) -> float:
    return datetime.fromtimestamp(t, tz).replace(minute=0, second=0, microsecond=0).timestamp()


def day_key(t: float, tz: tzinfo) -> str:
    return datetime.fromtimestamp(t, tz).strftime("%Y-%m-%d")


def _median(values: list[float]) -> float | None:
    v = sorted(values)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


class DoseTracker:

    def __init__(self, store: dict, tz: tzinfo) -> None:
        self.d = store
        self.d.setdefault("hours", [])
        self.d.setdefault("days", [])
        self.d.setdefault("last", None)
        self.tz = tz

    def add(self, t: float, rate: float | None, counted: bool, snow: bool = False, max_gap: float = MAX_GAP) -> bool:
        last = self.d.get("last")
        if last is not None and t <= last:
            if t < last - max_gap:
                self.d["last"] = t
            return False
        self.d["last"] = t
        if last is None or not counted or rate is None or not math.isfinite(rate) or rate < 0:
            return False
        dt = t - last
        if dt > max_gap:
            return False
        dose = rate * dt / 3600.0
        h = hour_start(t, self.tz)
        hours = self.d["hours"]
        if hours and hours[-1][0] == h:
            hours[-1][1] += dose
            hours[-1][2] += dt
            hours[-1][3] = int(bool(hours[-1][3]) or snow)
        else:
            hours.append([h, dose, dt, int(snow)])
            del hours[: max(0, len(hours) - HOURS_KEEP)]
        day = day_key(t, self.tz)
        days = self.d["days"]
        if days and days[-1][0] == day:
            days[-1][1] += dose
            days[-1][2] += dt
        else:
            if days and days[-1][3] is None:
                days[-1][3] = self.baseline(t)
            days.append([day, dose, dt, None])
            del days[: max(0, len(days) - DAYS_KEEP)]
        return True

    def _full_hours(self, now: float, seconds: float) -> list[list]:
        return [h for h in self.d["hours"] if now - seconds <= h[0] and h[0] + 3600 <= now and h[2] >= FULL_HOUR]

    def baseline(self, now: float) -> float | None:
        hrs = self._full_hours(now, BASE_DAYS * 86400)
        if len(hrs) < BASE_MIN_HOURS:
            return None
        return _median([h[1] / h[2] * 3600.0 for h in hrs])

    def last_hour(self, now: float) -> dict | None:
        hrs = self._full_hours(now, 2 * 3600)
        if not hrs:
            return None
        h = hrs[-1]
        return {"start": h[0], "rate": h[1] / h[2] * 3600.0}

    def mean_rate(self, now: float, seconds: float) -> float | None:
        hrs = [h for h in self.d["hours"] if now - seconds <= h[0]]
        cov = sum(h[2] for h in hrs)
        if cov < min(seconds / 4, 6 * 3600):
            return None
        return sum(h[1] for h in hrs) / cov * 3600.0

    @staticmethod
    def _excess(day: list, base: float | None) -> float | None:
        b = day[3] if day[3] is not None else base
        if b is None:
            return None
        return max(0.0, day[1] - b * day[2] / 3600.0)

    def summary(self, now: float) -> dict:
        today = day_key(now, self.tz)
        month, year = today[:7], today[:4]
        base = self.baseline(now)
        days = self.d["days"]
        out = {"baseline": base}
        for key, prefix in (("day", today), ("month", month), ("year", year)):
            sel = [d for d in days if d[0].startswith(prefix)]
            if not sel:
                out[key] = {"dose": 0.0 if days else None, "excess": 0.0 if days and base is not None else None,
                            "covered_s": 0.0, "days": 0}
                continue
            ex = [self._excess(d, base) for d in sel]
            out[key] = {"dose": sum(d[1] for d in sel), "covered_s": sum(d[2] for d in sel), "days": len(sel),
                        "excess": None if any(x is None for x in ex) else sum(ex)}
        start = datetime.fromtimestamp(now, self.tz).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        out["day"]["coverage"] = min(1.0, out["day"]["covered_s"] / max(now - start, 1.0))
        hrs = [h for h in self.d["hours"] if now - BASE_DAYS * 86400 <= h[0]]
        cov = sum(h[2] for h in hrs)
        rate = sum(h[1] for h in hrs) / cov * 3600.0 if cov >= ESTIMATE_MIN_S else None
        out["estimate"] = {"msv_year": rate * 8.76 if rate is not None else None, "rate": rate,
                           "basis_hours": round(cov / 3600.0, 1)}
        snow = [h[1] / h[2] * 3600 for h in self._full_hours(now, BASE_DAYS * 86400) if h[3]]
        dry = [h[1] / h[2] * 3600 for h in self._full_hours(now, BASE_DAYS * 86400) if not h[3]]
        out["snow_effect"] = ((sum(snow) / len(snow)) / (sum(dry) / len(dry)) - 1) * 100 \
            if len(snow) >= EFFECT_MIN[0] and len(dry) >= EFFECT_MIN[1] and sum(dry) > 0 else None
        return out


class RadonTracker:

    def __init__(self, store: dict, tz: tzinfo) -> None:
        self.d = store
        self.d.setdefault("hours", [])
        self.d.setdefault("days", [])
        self.tz = tz

    def add(self, h: float, rate: float, sigma: float, dt: float, rain: bool, snow: bool) -> None:
        hours = self.d["hours"]
        if hours and hours[-1][0] >= h:
            return
        hours.append([h, rate, sigma, dt, int(rain), int(snow)])
        del hours[: max(0, len(hours) - HOURS_KEEP)]
        day = day_key(h, self.tz)
        days = self.d["days"]
        if days and days[-1][0] == day:
            days[-1][1] += rate * dt
            days[-1][2] += dt
            days[-1][3] += (sigma * dt) ** 2
        else:
            days.append([day, rate * dt, dt, (sigma * dt) ** 2])
            del days[: max(0, len(days) - DAYS_KEEP)]

    def averages(self, now: float, ref_rate: float | None) -> dict:
        out = {}
        if not ref_rate or ref_rate <= 0:
            return {k: None for k in RADON_PERIODS}
        today = day_key(now, self.tz)
        for key, (span, min_h) in RADON_PERIODS.items():
            if key == "1y":
                first = day_key(now - span, self.tz)
                rows = [(d[1], d[2], d[3]) for d in self.d["days"] if first < d[0] <= today]
            else:
                rows = [(h[1] * h[3], h[3], (h[2] * h[3]) ** 2) for h in self.d["hours"] if now - span < h[0] + 3600]
            dt = sum(r[1] for r in rows)
            if dt < min_h * 3600:
                out[key] = None
                continue
            mean = sum(r[0] for r in rows) / dt
            sig = math.sqrt(sum(r[2] for r in rows)) / dt
            out[key] = {"index": round(max(mean, 0.0) / ref_rate * 100, 1), "sigma": round(sig / ref_rate * 100, 1),
                        "hours": round(dt / 3600, 1)}
        return out

    def profile(self, now: float, ref_rate: float | None) -> dict | None:
        if not ref_rate or ref_rate <= 0:
            return None
        slots: list[list[float]] = [[] for _ in range(24)]
        for h in self.d["hours"]:
            if now - 30 * 86400 <= h[0]:
                slots[datetime.fromtimestamp(h[0], self.tz).hour].append(h[1])
        if any(len(s) < PROFILE_MIN for s in slots):
            return None
        vals = [round(max(sum(s) / len(s), 0.0) / ref_rate * 100, 1) for s in slots]
        return {"values": vals, "peak_hour": max(range(24), key=lambda i: vals[i]),
                "low_hour": min(range(24), key=lambda i: vals[i]), "days": round(min(len(s) for s in slots))}

    def rain_effect(self, now: float) -> float | None:
        wet = [h[1] for h in self.d["hours"] if now - 30 * 86400 <= h[0] and h[4]]
        dry = [h[1] for h in self.d["hours"] if now - 30 * 86400 <= h[0] and not h[4]]
        if len(wet) < EFFECT_MIN[0] or len(dry) < EFFECT_MIN[1]:
            return None
        md = sum(dry) / len(dry)
        if md <= 0:
            return None
        return round((sum(wet) / len(wet) / md - 1) * 100, 1)
