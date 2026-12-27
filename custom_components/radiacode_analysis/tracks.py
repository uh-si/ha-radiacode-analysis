from __future__ import annotations

import math
from datetime import datetime, tzinfo

import numpy as np

CLASSES = (0.1, 0.2, 0.5, 1.0, 5.0)
MAX_ACC = 50.0
STUCK_RUN = 5
MAX_STEP_S = 120.0
SPIKE_SPEED = 50.0
FLIGHT_SPEED = 70.0
LAG_MAX = 20
LAG_CELL = 8.0
LAG_GAIN = 0.9
HOT_CELL = 15.0
HOT_Z = 4.0
HOT_RATIO = 1.25
HOT_MAX = 20
HOT_MIN_POINTS = 3
CORR_S = 4.0
ENV_FLOOR = 0.05
ANCHOR_M = 15.0
LEVELS = (15.0, 60.0, 250.0, 1000.0)
M_LAT = 110540.0
M_LON = 111320.0


def epoch(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d.timestamp()


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def distance(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 6371000.0 * 2 * np.arcsin(np.sqrt(np.minimum(1.0, a)))


def _xy(lat: np.ndarray, lon: np.ndarray, lat0: float, lon0: float) -> tuple[np.ndarray, np.ndarray]:
    return (lon - lon0) * M_LON * math.cos(math.radians(lat0)), (lat - lat0) * M_LAT


def clean(points: list[dict]) -> dict:
    rows = []
    for p in points:
        t, lat, lon = epoch(p.get("t")), _num(p.get("lat")), _num(p.get("lon"))
        if t is None or lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        if lat == 0 and lon == 0:
            continue
        rows.append((t, lat, lon, _num(p.get("dose")), _num(p.get("cps")), _num(p.get("acc"))))
    rows.sort(key=lambda r: r[0])
    uniq = []
    for r in rows:
        if uniq and r[0] == uniq[-1][0]:
            continue
        uniq.append(r)
    removed = {"gps": 0, "stuck": 0, "empty": 0}
    keep = []
    for r in uniq:
        if r[5] is not None and r[5] > MAX_ACC:
            removed["gps"] += 1
        elif r[3] is None or r[3] < 0:
            removed["empty"] += 1
        else:
            keep.append(r)
    has_cps = sum(1 for r in keep if r[4] is not None) > 0.5 * max(len(keep), 1)
    if has_cps:
        keep = _drop_stuck(keep, removed)
    keep = _drop_spikes(keep, removed)
    arr = np.asarray([[r[0], r[1], r[2], r[3], np.nan if r[4] is None else r[4]] for r in keep],
                     dtype=float) if keep else np.zeros((0, 5))
    return {"t": arr[:, 0], "lat": arr[:, 1], "lon": arr[:, 2], "dose": arr[:, 3], "cps": arr[:, 4],
            "has_cps": has_cps, "removed": removed}


def _drop_stuck(rows: list, removed: dict) -> list:
    out, i = [], 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1][3] == rows[i][3] and rows[j + 1][4] == rows[i][4]:
            j += 1
        out.append(rows[i])
        if j - i + 1 >= STUCK_RUN:
            removed["stuck"] += j - i
        else:
            out.extend(rows[i + 1:j + 1])
        i = j + 1
    return out


def _drop_spikes(rows: list, removed: dict) -> list:
    if len(rows) < 3:
        return rows
    a = np.asarray([r[:3] for r in rows], float)
    dt = np.maximum(np.diff(a[:, 0]), 1e-3)
    d = distance(a[:-1, 1], a[:-1, 2], a[1:, 1], a[1:, 2])
    v = d / dt
    lim = max(SPIKE_SPEED, 5.0 * float(np.median(v)))
    bad = np.zeros(len(rows), bool)
    for i in range(1, len(rows) - 1):
        if v[i - 1] > lim and v[i] > lim:
            d2 = float(distance(a[i - 1, 1], a[i - 1, 2], a[i + 1, 1], a[i + 1, 2]))
            if d2 / max(a[i + 1, 0] - a[i - 1, 0], 1e-3) < lim / 2:
                bad[i] = True
    removed["gps"] += int(bad.sum())
    return [r for r, b in zip(rows, bad, strict=True) if not b]


def shift_positions(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, lag: float) -> tuple[np.ndarray, np.ndarray]:
    if not lag or len(t) < 2:
        return lat, lon
    tt = t - lag
    return np.interp(tt, t, lat), np.interp(tt, t, lon)


def _cell_rss(x: np.ndarray, y: np.ndarray, v: np.ndarray, size: float) -> tuple[float, int]:
    ix = np.floor(x / size).astype(np.int64)
    iy = np.floor(y / size).astype(np.int64)
    key = ix * 1_000_003 + iy
    order = np.argsort(key, kind="stable")
    k, vv = key[order], v[order]
    starts = np.flatnonzero(np.r_[True, k[1:] != k[:-1]])
    counts = np.diff(np.r_[starts, len(k)])
    sums = np.add.reduceat(vv, starts)
    means = np.repeat(sums / counts, counts)
    multi = np.repeat(counts >= 2, counts)
    return float(((vv - means) ** 2)[multi].sum()), int(multi.sum())


def estimate_lag(tr: dict) -> dict:
    t, lat, lon = tr["t"], tr["lat"], tr["lon"]
    v = tr["cps"] if tr["has_cps"] else tr["dose"]
    ok = np.isfinite(v)
    if ok.sum() < 60:
        return {"lag": 0.0, "found": False}
    t, lat, lon, v = t[ok], lat[ok], lon[ok], v[ok]
    if float(np.max(v)) < 1.5 * float(np.median(v)):
        return {"lag": 0.0, "found": False}
    lat0, lon0 = float(np.median(lat)), float(np.median(lon))
    res = []
    for lag in range(0, LAG_MAX + 1):
        la, lo = shift_positions(t, lat, lon, float(lag))
        x, y = _xy(la, lo, lat0, lon0)
        rss, n = _cell_rss(x, y, v, LAG_CELL)
        res.append((rss / max(n, 1), n))
    base = res[0][0]
    best = min(range(len(res)), key=lambda i: res[i][0])
    if best == 0 or base <= 0 or res[best][0] > LAG_GAIN * base or res[best][1] < 30:
        return {"lag": 0.0, "found": False}
    return {"lag": float(best), "found": True, "gain": round(1 - res[best][0] / base, 3)}


def _cells(lat: np.ndarray, lon: np.ndarray, size: float) -> tuple[np.ndarray, np.ndarray]:
    dlat = size / M_LAT
    iy = np.floor(lat / dlat).astype(np.int64)
    latc = (iy + 0.5) * dlat
    dlon = size / (M_LON * np.cos(np.radians(latc)))
    ix = np.floor(lon / dlon).astype(np.int64)
    return iy, ix


def cell_bounds(iy: int, ix: int, size: float) -> tuple[float, float, float, float]:
    dlat = size / M_LAT
    latc = (iy + 0.5) * dlat
    dlon = size / (M_LON * math.cos(math.radians(latc)))
    return iy * dlat, ix * dlon, (iy + 1) * dlat, (ix + 1) * dlon


def aggregate(lat: np.ndarray, lon: np.ndarray, dose: np.ndarray, w: np.ndarray, size: float) -> dict:
    iy, ix = _cells(lat, lon, size)
    out: dict[tuple[int, int], list] = {}
    for a, b, d, ww in zip(iy.tolist(), ix.tolist(), dose.tolist(), w.tolist(), strict=True):
        c = out.get((a, b))
        if c is None:
            out[(a, b)] = [d * ww, ww, d, 1, d * d * ww]
        else:
            c[0] += d * ww
            c[1] += ww
            c[2] = max(c[2], d)
            c[3] += 1
            c[4] += d * d * ww
    return out


def _weights(t: np.ndarray) -> np.ndarray:
    if len(t) < 2:
        return np.ones(len(t))
    dt = np.diff(t)
    w = np.empty(len(t))
    w[0] = min(dt[0], MAX_STEP_S)
    w[1:] = np.minimum(dt, MAX_STEP_S)
    return np.maximum(w, 0.0)


def hotspots(cells: dict, size: float) -> tuple[list[dict], float | None]:
    if len(cells) < 5:
        return [], None
    means = {k: c[0] / c[1] if c[1] > 0 else c[2] for k, c in cells.items()}
    vals = np.asarray(list(means.values()))
    bg = float(np.median(vals))
    wsum = sum(c[1] for c in cells.values())
    within = sum(max(c[4] - c[0] * c[0] / c[1], 0.0) for c in cells.values() if c[1] > 0) / max(wsum, 1e-9)
    stat = {k: within / max(1.0, c[1] / CORR_S) for k, c in cells.items()}
    mad = 1.4826 * float(np.median(np.abs(vals - bg)))
    env = max(mad * mad - float(np.median(list(stat.values()))), (ENV_FLOOR * bg) ** 2, 1e-12)
    hot = {k for k, m in means.items() if cells[k][3] >= HOT_MIN_POINTS and m >= HOT_RATIO * bg
           and m - bg >= HOT_Z * math.sqrt(stat[k] + env)}
    clusters, seen = [], set()
    for k in sorted(hot, key=lambda k: -means[k]):
        if k in seen:
            continue
        group, todo = [], [k]
        seen.add(k)
        while todo:
            c = todo.pop()
            group.append(c)
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    n = (c[0] + da, c[1] + db)
                    if n in hot and n not in seen:
                        seen.add(n)
                        todo.append(n)
        top = max(group, key=lambda g: means[g])
        s, w, n_, e = cell_bounds(top[0], top[1], size)
        clusters.append({"lat": round((s + n_) / 2, 6), "lon": round((w + e) / 2, 6), "mean": round(means[top], 4),
                         "max": round(max(cells[g][2] for g in group), 4), "ratio": round(means[top] / bg, 2) if bg else None,
                         "cells": len(group), "points": int(sum(cells[g][3] for g in group))})
    clusters.sort(key=lambda c: -c["mean"])
    return clusters[:HOT_MAX], bg


def path_length(lat: np.ndarray, lon: np.ndarray) -> tuple[float, list[float]]:
    total, steps = 0.0, []
    if len(lat) < 2:
        return 0.0, steps
    a = 0
    for i in range(1, len(lat)):
        d = float(distance(lat[a], lon[a], lat[i], lon[i]))
        if d >= ANCHOR_M:
            total += d
            steps.append(i)
            a = i
    return total, steps


def summarize(tr: dict, lag: float, tz: tzinfo) -> dict:
    t, lat, lon, dose = tr["t"], tr["lat"], tr["lon"], tr["dose"]
    n = len(t)
    out = {"points": n, "removed": tr["removed"], "lag_s": lag}
    if n == 0:
        return out
    w = _weights(t)
    km, steps = path_length(lat, lon)
    idx = [0] + steps
    speeds = np.asarray([float(distance(lat[a], lon[a], lat[b], lon[b])) / max(t[b] - t[a], 1e-3)
                         for a, b in zip(idx, idx[1:])]) if len(idx) > 1 else np.zeros(0)
    la, lo = shift_positions(t, lat, lon, lag)
    i_max = int(np.argmax(dose))
    cls = np.searchsorted(np.asarray(CLASSES), dose, side="right")
    classes = [round(float(w[cls == i].sum())) for i in range(len(CLASSES) + 1)]
    cells = aggregate(la, lo, dose, np.maximum(w, 1.0), HOT_CELL)
    hot, bg = hotspots(cells, HOT_CELL)
    covered = float(w.sum())
    out.update({
        "start": float(t[0]), "end": float(t[-1]), "day": datetime.fromtimestamp(float(t[0]), tz).strftime("%Y-%m-%d"),
        "duration_s": round(float(t[-1] - t[0])), "km": round(km / 1000, 3),
        "dose_mean": round(float((dose * w).sum() / covered), 4) if covered > 0 else round(float(dose.mean()), 4),
        "dose_max": round(float(dose[i_max]), 4), "max_at": [round(float(la[i_max]), 6), round(float(lo[i_max]), 6)],
        "dose_usv": round(float((dose * w).sum()) / 3600.0, 4), "classes": classes,
        "flight": bool(len(speeds) and float(np.median(speeds)) > FLIGHT_SPEED),
        "speed_kmh": round(km / max(float(t[-1] - t[0]), 1.0) * 3.6, 1) if km > 0 else None,
        "bbox": [round(float(lat.min()), 6), round(float(lon.min()), 6), round(float(lat.max()), 6),
                 round(float(lon.max()), 6)],
        "hotspots": hot, "background": round(bg, 4) if bg is not None else None})
    return out


def build(points: list[dict], tz: tzinfo) -> dict | None:
    tr = clean(points)
    if len(tr["t"]) < 2:
        return None
    lag = estimate_lag(tr)
    summ = summarize(tr, lag["lag"], tz)
    summ["lag_found"] = lag["found"]
    pts = [[round(float(a), 1), round(float(b), 6), round(float(c), 6), round(float(d), 4),
            None if not np.isfinite(e) else round(float(e), 2)]
           for a, b, c, d, e in zip(tr["t"], tr["lat"], tr["lon"], tr["dose"], tr["cps"], strict=True)]
    return {"summary": summ, "points": pts}


def arrays(points: list[list]) -> dict:
    a = np.asarray([p[:4] for p in points], float) if points else np.zeros((0, 4))
    return {"t": a[:, 0], "lat": a[:, 1], "lon": a[:, 2], "dose": a[:, 3]}


def grid(tracks: list[tuple[list[list], float]], level: int) -> dict:
    size = LEVELS[max(0, min(level, len(LEVELS) - 1))]
    total: dict[tuple[int, int], list] = {}
    for pts, lag in tracks:
        a = arrays(pts)
        if not len(a["t"]):
            continue
        la, lo = shift_positions(a["t"], a["lat"], a["lon"], lag)
        cells = aggregate(la, lo, a["dose"], np.maximum(_weights(a["t"]), 1.0), size)
        for k, c in cells.items():
            o = total.get(k)
            if o is None:
                total[k] = [c[0], c[1], c[2], c[3], c[4], 1]
            else:
                o[0] += c[0]
                o[1] += c[1]
                o[2] = max(o[2], c[2])
                o[3] += c[3]
                o[4] += c[4]
                o[5] += 1
    hot, bg = hotspots(total, size)
    rows = []
    for (iy, ix), c in total.items():
        s, w, n, e = cell_bounds(iy, ix, size)
        rows.append([round(s, 6), round(w, 6), round(n, 6), round(e, 6), round(c[0] / c[1], 4) if c[1] > 0 else c[2],
                     round(c[2], 4), c[3], c[5], round(c[1])])
    return {"size_m": size, "cells": rows, "hotspots": hot, "background": round(bg, 4) if bg is not None else None}
