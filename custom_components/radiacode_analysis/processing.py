from __future__ import annotations

import math
import re
from datetime import datetime

import numpy as np

from .analysis import Analyzer, Spectrum
from .i18n import LocalizedError, T, cat, comma_list
from .importers import parse_file

DISPLAY_BINS = 256
MAX_ROWS = 480


def model_of(serial: str | None, fallback: str | None = None) -> str | None:
    m = re.match(r"(RC-\d+G?)", (serial or "").upper())
    return m.group(1) if m else fallback


def spec_of(item: dict, coeffs: tuple | None = None) -> Spectrum:
    a = coeffs if item.get("needs_calibration") and coeffs else (item["a0"], item["a1"], item["a2"])
    return Spectrum.from_lists(item["counts"], item["duration"], *a)


def _nm(n: dict) -> dict:
    return {"de": n["name"], "en": n.get("name_en") or n["name"]}


def _round(v, n=3):
    return None if v is None else round(float(v), n)


def display_spectrum(an: Analyzer, sp: Spectrum, gain: float, low: float) -> dict:
    e = an.apply_cal(sp.energies(), gain, low)
    return {"counts": [int(x) for x in sp.counts], "energies": [round(float(x), 2) for x in e],
            "duration": sp.duration}


def _edges(e: np.ndarray) -> np.ndarray:
    mid = (e[1:] + e[:-1]) / 2
    return np.concatenate([[e[0] - (e[1] - e[0]) / 2], mid, [e[-1] + (e[-1] - e[-2]) / 2]])


def rebin_counts(counts, e_src, e_dst) -> tuple[np.ndarray, str | None]:
    c = np.asarray(counts, float)
    es, ed = np.asarray(e_src, float), np.asarray(e_dst, float)
    if len(es) == len(ed) and np.max(np.abs(es - ed)) < 0.05:
        return c, None
    if len(es) < 3 or np.any(np.diff(es) <= 0) or np.any(np.diff(ed) <= 0):
        raise LocalizedError("err.bad_scale")
    cum = np.concatenate([[0.0], np.cumsum(c)])
    at = np.interp(_edges(ed), _edges(es), cum, left=0.0, right=float(cum[-1]))
    out = np.maximum(np.diff(at), 0.0)
    i = int(np.argmin(np.abs(ed - 662)))
    shift = (np.interp(i, np.arange(len(es)), es) - ed[i]) if i < len(es) else 0.0
    return out, T("note.rebinned", d=abs(float(shift)))


def haversine(a: dict, b: dict) -> float:
    r = 6371000.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, h)))


def analyze_import(db, filename: str, data: bytes, calibrations: dict, own: dict | None) -> dict:
    items = parse_file(filename, data)
    own = own or {}
    coeffs = (own["a0"], own["a1"], own["a2"]) if own.get("a1") else None
    background = next((i for i in items if i["type"] == "background"), None)
    out_items = []
    for it in items:
        if it["type"] == "background" and len(items) > 1:
            continue
        serial = it.get("serial") or ""
        model = model_of(serial, model_of(it.get("model")) or own.get("model"))
        an = Analyzer(db, model)
        cal = calibrations.get(serial) or (own if it.get("needs_calibration") else None)
        gain = cal.get("gain") if cal else None
        low = cal.get("low") if cal else None
        rec = {"kind": it["type"], "name": it.get("name") or "", "serial": serial, "model": model,
               "start": it.get("start"), "duration": it.get("duration"), "notes": []}
        rec["notes"].extend(it.get("notes") or [])
        if cal and it["type"] != "track":
            rec["notes"].append(T("note.cal_from_device"))
        if it["type"] == "track":
            pts = [p for p in it["points"] if p.get("lat") is not None]
            doses = [p["dose"] for p in pts if isinstance(p.get("dose"), (int, float))]
            dist = sum(haversine(a, b) for a, b in zip(pts, pts[1:]))
            mx = max(pts, key=lambda p: p.get("dose") or 0) if doses else None
            rec.update({"points": [{"t": p.get("t"), "lat": round(p["lat"], 6), "lon": round(p["lon"], 6),
                                    "dose": _round(p.get("dose"), 4), "cps": _round(p.get("cps"), 2),
                                    "acc": _round(p["acc"], 1) if isinstance(p.get("acc"), (int, float)) else None}
                                   for p in pts],
                        "stats": {"points": len(pts), "distance_m": round(dist),
                                  "dose_max": _round(max(doses), 4) if doses else None,
                                  "dose_mean": _round(sum(doses) / len(doses), 4) if doses else None,
                                  "dose_max_at": {"lat": mx["lat"], "lon": mx["lon"], "t": mx.get("t")} if mx else None,
                                  "source_unit": it.get("source_unit")},
                        "category": "keine", "summary": T("sum.track", n=len(pts), km=dist / 1000)})
            if doses:
                rec["summary"] = cat(rec["summary"], T("sum.track_max", d=max(doses)))
            out_items.append(rec)
            continue
        sp = spec_of(it, coeffs)
        if sp.counts.sum() <= 0:
            rec.update({"category": "keine", "summary": T("sum.empty")})
            out_items.append(rec)
            continue
        res = an.analyze(sp, gain=gain, low=low)
        g, lw = res.gain, res.low
        rec["result"] = res.as_dict()
        rec["spectrum"] = display_spectrum(an, sp, g, lw)
        rec["category"], rec["summary"] = res.category, res.summary
        if background is not None and it is not background:
            bg = spec_of(background, coeffs)
            rd = an.analyze_difference(sp, bg, gain=g, low=lw)
            rec["result_difference"] = rd.as_dict()
            rec["background"] = display_spectrum(an, bg, g, lw)
            rec["summary"] = rd.summary if rd.ok else rec["summary"]
            rec["category"] = rd.category if rd.ok else rec["category"]
        if it["type"] == "spectrogram" and it.get("samples"):
            rec.update(spectrogram_info(an, it, sp, g, lw))
            hot = rec.get("hotspot_result")
            if hot and hot.get("category") == "künstlich":
                rec["category"] = "künstlich"
                rec["summary"] = T("sum.hotspot", s=hot["summary"])
        out_items.append(rec)
    cats = [r.get("category") for r in out_items]
    category = "künstlich" if "künstlich" in cats else "natürlich" if "natürlich" in cats else "keine"
    art, nat = [], []
    for r in out_items:
        for key in ("result_difference", "result"):
            res = r.get(key)
            if res and res.get("nuclides"):
                for n in res["nuclides"]:
                    (nat if n["group"] == "natürlich" else art).append(_nm(n))
                break
        hot = r.get("hotspot_result") or {}
        art += [_nm(n) for n in hot.get("nuclides", []) if n["group"] != "natürlich"]
    found = []
    for x in art + nat:
        if x not in found:
            found.append(x)
    summary = comma_list(found) if found else (out_items[0]["summary"] if out_items else T("sum.no_data_file"))
    return {"name": filename, "category": category, "summary": summary, "items": out_items,
            "kinds": sorted({r["kind"] for r in out_items})}


def spectrogram_info(an: Analyzer, it: dict, total: Spectrum, gain: float, low: float) -> dict:
    samples = it["samples"]
    n = len(total.counts) + 1
    cps = []
    for s in samples:
        dt = float(s.get("dt") or 0)
        cps.append(sum(s["counts"]) / dt if dt > 0 else 0.0)
    t = [s.get("t") for s in samples]
    rows = rows_matrix([np.asarray(s["counts"][: n - 1], float) for s in samples],
                       [float(s.get("dt") or 0) for s in samples])
    info = {"timeline": {"t": t, "cps": [round(c, 2) for c in cps]}, "spectrogram": rows}
    arr = np.asarray(cps)
    if len(arr) >= 10 and arr.mean() > 0:
        thr = np.percentile(arr, 90)
        hot = arr >= thr
        mean = float(arr[~hot].mean()) if (~hot).any() else 0.0
        if (~hot).sum() >= 5 and float(arr[hot].mean()) > mean + 3 * max(math.sqrt(mean / max(np.median(
                [s.get("dt") or 1 for s in samples]), 1)), 1e-6):
            hc = np.zeros(n - 1); hd = 0.0; bc = np.zeros(n - 1); bd = 0.0
            for s, h in zip(samples, hot):
                c = np.asarray(s["counts"][: n - 1], float)
                if h:
                    hc += c; hd += float(s.get("dt") or 0)
                else:
                    bc += c; bd += float(s.get("dt") or 0)
            if hd > 0 and bd > 0:
                rd = an.analyze_difference(Spectrum(hc, hd, total.a0, total.a1, total.a2),
                                           Spectrum(bc, bd, total.a0, total.a1, total.a2), gain=gain, low=low)
                info["hotspot_result"] = rd.as_dict()
                info["hotspot_samples"] = int(hot.sum())
    return info


def rows_matrix(rows: list[np.ndarray], dts: list[float], times: list | None = None) -> dict:
    if not rows:
        return {"rows": [], "dt": [], "t": []}
    n = len(rows[0])
    f = max(1, n // DISPLAY_BINS)
    step = max(1, math.ceil(len(rows) / MAX_ROWS))
    out, odt, ot = [], [], []
    for i in range(0, len(rows), step):
        c = np.sum(rows[i:i + step], axis=0)
        d = float(sum(dts[i:i + step]))
        c = c[: (len(c) // f) * f].reshape(-1, f).sum(axis=1)
        out.append([round(float(v) / d, 4) if d > 0 else 0 for v in c])
        odt.append(d)
        if times:
            ot.append(times[min(i + step, len(times)) - 1])
    return {"rows": out, "dt": odt, "t": ot, "merge": f}


def iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
