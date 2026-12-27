from __future__ import annotations

import math

import numpy as np

K40_LINE = 1460.8
K40_YIELD = 0.1066
K_SPECIFIC_BQ_PER_G = 31.7
KCL_POTASSIUM_PCT = 52.4
WINDOW_FRACTION = math.erf(2.3548 / math.sqrt(2))
SYSTEMATIC_OTHER = 0.15
RADON_REGIONS = ((225.0, 390.0), (545.0, 700.0), (1060.0, 1200.0))

ACTIVITY_LINES = {
    "Cs-137": (661.7, 0.851),
    "Cs-134": (795.9, 0.855),
    "K-40": (K40_LINE, K40_YIELD),
    "I-131": (364.5, 0.815),
    "Co-60": (1332.5, 0.9998),
}
ALWAYS = ("Cs-137", "K-40")
LIMITS = {"general": 600.0, "milk_infant": 370.0}
DOSE_COEF = {"Cs-137": 1.3e-8, "Cs-134": 1.9e-8, "I-131": 2.2e-8, "Co-60": 3.4e-9}
WEEKS = 52
MATERIAL_REGIONS = ((280.0, 420.0), (440.0, 700.0), (700.0, 1020.0), (1050.0, 1300.0), (1340.0, 1560.0),
                    (1680.0, 1840.0), (2450.0, 2780.0))
MATERIAL_SYSTEMATIC = {"Ra-226": 0.2, "Th-232": 0.2, "K-40": 0.0}
INDEX_DIVISOR = {"Ra-226": 300.0, "Th-232": 200.0, "K-40": 3000.0}
INDEX_LIMITS = {"bulk": (0.5, 1.0), "surface": (2.0, 6.0)}
DECAY_Z = 5.0
DECAY_MAX_S = 400 * 86400


def peak_area(counts: np.ndarray, var: np.ndarray, e: np.ndarray, width: float, e0: float) -> dict | None:
    win = np.abs(e - e0) <= width
    left = (e >= e0 - 2.3 * width) & (e < e0 - 1.3 * width)
    right = (e > e0 + 1.3 * width) & (e <= e0 + 2.3 * width)
    if win.sum() < 2 or left.sum() < 1 or right.sum() < 1:
        return None
    cl, cr = float(counts[left].mean()), float(counts[right].mean())
    vl = float(var[left].sum()) / left.sum() ** 2
    vr = float(var[right].sum()) / right.sum() ** 2
    el, er = float(e[left].mean()), float(e[right].mean())
    ew = e[win]
    cont = cl + (cr - cl) * (ew - el) / max(er - el, 1e-9)
    n = int(win.sum())
    gross = float(counts[win].sum())
    cont_sum = float(cont.sum())
    var_cont = n * n * (vl + vr) / 4.0
    net = gross - cont_sum
    sigma = math.sqrt(max(float(var[win].sum()) + var_cont, 1.0))
    return {"net": net / WINDOW_FRACTION, "sigma": sigma / WINDOW_FRACTION, "sigma0": sigma / WINDOW_FRACTION,
            "gross": gross, "continuum": cont_sum}


def potassium_activity(mass_g: float, k_pct: float) -> float:
    return float(mass_g) * float(k_pct) / 100.0 * K_SPECIFIC_BQ_PER_G


def calibrate(diff: np.ndarray, var: np.ndarray, e: np.ndarray, fwhm, seconds: float, mass_g: float,
              k_pct: float) -> dict:
    pa = peak_area(diff, var, e, float(fwhm(K40_LINE)), K40_LINE)
    act = potassium_activity(mass_g, k_pct)
    if pa is None or seconds <= 0 or act <= 0:
        return {"ok": False, "reason": "cal.no_peak"}
    z = pa["net"] / pa["sigma"] if pa["sigma"] > 0 else 0.0
    if z < 10:
        return {"ok": False, "reason": "cal.too_weak", "z": round(z, 1)}
    eff = pa["net"] / seconds / (act * K40_YIELD)
    return {"ok": True, "eff_k40": eff, "rel_sigma": pa["sigma"] / pa["net"], "activity_bq": act, "z": round(z, 1),
            "net_cps": pa["net"] / seconds}


def activities(diff: np.ndarray, var: np.ndarray, e: np.ndarray, fwhm, eff_rel, seconds: float, mass_g: float,
               geometry: dict, found: set[str]) -> dict:
    kg = float(mass_g) / 1000.0
    out = []
    for key, (line, yld) in ACTIVITY_LINES.items():
        if key not in ALWAYS and key not in found:
            continue
        pa = peak_area(diff, var, e, float(fwhm(line)), line)
        if pa is None:
            continue
        eff = geometry["eff_k40"] * eff_rel(line) / eff_rel(K40_LINE)
        k = 1.0 / (seconds * eff * yld * kg)
        sys_rel = 0.0 if key == "K-40" else SYSTEMATIC_OTHER
        ld = 2.71 / WINDOW_FRACTION + 3.29 * pa["sigma0"]
        value = pa["net"] * k
        stat = pa["sigma"] * k
        total = math.sqrt(stat ** 2 + (value * geometry.get("rel_sigma", 0.0)) ** 2 + (value * sys_rel) ** 2)
        detected = pa["net"] > 1.645 * pa["sigma0"] and (key in found or pa["net"] > ld)
        out.append({"key": key, "line": line, "bq_kg": round(value, 2), "sigma": round(total, 2),
                    "mda": round(ld * k, 2), "detected": bool(detected)})
    cs = [x for x in out if x["key"] in ("Cs-137", "Cs-134")]
    cs_sum = sum(x["bq_kg"] for x in cs if x["detected"])
    cs_sigma = math.sqrt(sum(x["sigma"] ** 2 for x in cs if x["detected"]))
    return {"mass_g": float(mass_g), "geometry": geometry.get("name"), "geometry_id": geometry.get("id"),
            "items": out, "radiocesium": round(cs_sum, 2), "radiocesium_sigma": round(cs_sigma, 2),
            "radiocesium_detected": any(x["detected"] for x in cs),
            "radiocesium_mda": round(next((x["mda"] for x in cs if x["key"] == "Cs-137"), 0.0), 2),
            "limits": LIMITS}


def intake_dose(items: list[dict], g_week: float) -> dict | None:
    if not g_week or g_week <= 0:
        return None
    kg_year = float(g_week) * WEEKS / 1000.0
    out, total, total_sigma = [], 0.0, 0.0
    for it in items:
        coef = DOSE_COEF.get(it["key"])
        if coef is None:
            continue
        k = kg_year * coef * 1e6
        row = {"key": it["key"], "coef": coef, "detected": bool(it["detected"])}
        if it["detected"]:
            row.update(usv=round(max(it["bq_kg"], 0.0) * k, 3), sigma=round(it["sigma"] * k, 3))
            total += row["usv"]
            total_sigma = math.sqrt(total_sigma ** 2 + row["sigma"] ** 2)
        else:
            row["below"] = round(it["mda"] * k, 3)
        if "name" in it:
            row["name"] = it["name"]
        out.append(row)
    return {"g_week": float(g_week), "kg_year": round(kg_year, 3), "items": out, "usv": round(total, 3),
            "sigma": round(total_sigma, 3), "detected": any(r["detected"] for r in out)}


def material_lines(db) -> dict[str, dict]:
    rn, th = radon_lines(db)
    return {"Ra-226": rn, "Th-232": th, "K-40": {K40_LINE: K40_YIELD}, "Cs-137": {661.7: 0.851}}


def _material_fit(diff: np.ndarray, var: np.ndarray, e: np.ndarray, fwhm, eff, lines: dict[str, dict]):
    de = np.gradient(e)
    masks = [(e >= a) & (e <= b) for a, b in MATERIAL_REGIONS]
    masks = [m for m in masks if m.sum() >= 6]
    if not masks:
        return None
    sel = np.any(masks, axis=0)
    cols = [_line_model(lines[k], e, de, fwhm, eff)[sel] for k in lines]
    for m in masks:
        a, b = float(e[m].min()), float(e[m].max())
        x = (e - (a + b) / 2) / max((b - a) / 2, 1e-9)
        for p in range(3):
            cols.append(np.where(m, x ** p, 0.0)[sel])
    x_mat = np.column_stack(cols)
    w = 1.0 / var[sel]
    try:
        cov = np.linalg.inv(x_mat.T @ (x_mat * w[:, None]))
    except np.linalg.LinAlgError:
        return None
    beta = cov @ (x_mat.T @ (diff[sel] * w))
    chi2 = float((((diff[sel] - x_mat @ beta) ** 2) * w).sum())
    return beta, cov, chi2


def material(diff: np.ndarray, var: np.ndarray, e: np.ndarray, fwhm, eff, seconds: float, mass_g: float,
             geometry: dict, lines: dict[str, dict], usage: str = "bulk") -> dict | None:
    diff = np.asarray(diff, float)
    var = np.maximum(np.asarray(var, float), 1.0)
    e = np.asarray(e, float)[: len(diff)]
    if seconds <= 0 or mass_g <= 0 or not geometry.get("eff_k40"):
        return None
    best = None
    for off, scale in [(o, s) for o in (-8.0, -4.0, 0.0, 4.0, 8.0) for s in (0.99, 1.0, 1.01)]:
        r = _material_fit(diff, var, off + scale * e, fwhm, eff, lines)
        if r and (best is None or r[2] < best[0]):
            best = (r[2], off, scale)
    if best is None:
        return None
    _c, o0, s0 = best
    for off, scale in [(o0 + do, s0 + ds) for do in (-2.0, 0.0, 2.0) for ds in (-0.005, 0.0, 0.005)]:
        r = _material_fit(diff, var, off + scale * e, fwhm, eff, lines)
        if r and r[2] < best[0]:
            best = (r[2], off, scale)
    _c, off, scale = best
    beta, cov, _chi2 = _material_fit(diff, var, off + scale * e, fwhm, eff, lines)
    keys = list(lines)
    kg = float(mass_g) / 1000.0
    scale_bq = float(eff(K40_LINE)) / (seconds * float(geometry["eff_k40"]) * kg)
    rel_cal = float(geometry.get("rel_sigma", 0.0))
    items = []
    for i, key in enumerate(keys):
        if key not in MATERIAL_SYSTEMATIC:
            continue
        sb = math.sqrt(max(cov[i, i], 0.0))
        value = float(beta[i]) * scale_bq
        stat = sb * scale_bq
        total = math.sqrt(stat ** 2 + (value * rel_cal) ** 2 + (value * MATERIAL_SYSTEMATIC[key]) ** 2)
        items.append({"key": key, "bq_kg": round(value, 2), "sigma": round(total, 2),
                      "mda": round(3.29 * stat, 2), "detected": bool(beta[i] > 1.645 * sb)})
    by = {it["key"]: it for it in items}
    idx = sum((by[k]["bq_kg"] if by[k]["detected"] else by[k]["mda"]) / INDEX_DIVISOR[k] for k in INDEX_DIVISOR)
    idx_sigma = math.sqrt(sum((by[k]["sigma"] / INDEX_DIVISOR[k]) ** 2 for k in INDEX_DIVISOR if by[k]["detected"]))
    usage = usage if usage in INDEX_LIMITS else "bulk"
    low, high = INDEX_LIMITS[usage]
    level = "low" if idx <= low else "medium" if idx <= high else "high"
    return {"items": items, "index": round(idx, 3), "index_sigma": round(idx_sigma, 3),
            "upper_bound": any(not by[k]["detected"] for k in INDEX_DIVISOR), "usage": usage,
            "limits": [low, high], "level": level, "mass_g": float(mass_g),
            "energy_fit": [round(off, 1), round(scale, 4)]}


def decay_forecast(nuclides: list[dict], half_life, t_ref: float) -> list[dict]:
    out = []
    for n in nuclides:
        if n.get("group") == "natürlich":
            continue
        hl = half_life(n["key"])
        z = n.get("fit_sigma")
        if not hl or hl > DECAY_MAX_S or z is None:
            continue
        secs = hl * math.log2(z / DECAY_Z) if z > DECAY_Z else 0.0
        out.append({"key": n["key"], "half_life_s": float(hl), "seconds": round(secs), "until": t_ref + secs})
    return out


def radon_lines(db) -> tuple[dict, dict]:
    rn: dict[float, float] = {}
    for sym in ("Pb214", "Bi214"):
        for e, i in db.own_lines(sym).items():
            if 40.0 < e < 3000.0 and e != 511.0:
                rn[e] = rn.get(e, 0.0) + i
    th = {e: i for e, i in db.library_lines("Th-232-Reihe").items() if 40.0 < e < 3000.0 and e != 511.0}
    return rn, th


def _line_model(lines: dict, e: np.ndarray, de: np.ndarray, fwhm, eff) -> np.ndarray:
    m = np.zeros_like(e)
    for e0, i in lines.items():
        if i < 1e-3:
            continue
        s = float(fwhm(e0)) / 2.3548
        sel = np.abs(e - e0) < 5.0 * s
        if sel.any():
            m[sel] += i * float(eff(e0)) * np.exp(-0.5 * ((e[sel] - e0) / s) ** 2) * de[sel] / (s * 2.5066)
    return m


def progeny_fit(counts: np.ndarray, e: np.ndarray, fwhm, eff, lines: tuple[dict, dict]) -> dict | None:
    counts = np.asarray(counts, float)
    e = np.asarray(e, float)[: len(counts)]
    de = np.gradient(e)
    masks = [(e >= a) & (e <= b) for a, b in RADON_REGIONS]
    masks = [m for m in masks if m.sum() >= 6]
    if not masks:
        return None
    sel = np.any(masks, axis=0)
    cols = [_line_model(lines[0], e, de, fwhm, eff)[sel], _line_model(lines[1], e, de, fwhm, eff)[sel]]
    for m in masks:
        a, b = float(e[m].min()), float(e[m].max())
        x = (e - (a + b) / 2) / max((b - a) / 2, 1e-9)
        for p in range(3):
            cols.append(np.where(m, x ** p, 0.0)[sel])
    x_mat = np.column_stack(cols)
    y = counts[sel]
    w = 1.0 / np.maximum(y, 1.0)
    beta = cov = None
    for _ in range(3):
        a_mat = x_mat.T @ (x_mat * w[:, None])
        try:
            cov = np.linalg.inv(a_mat)
        except np.linalg.LinAlgError:
            return None
        beta = cov @ (x_mat.T @ (y * w))
        w = 1.0 / np.maximum(x_mat @ beta, 1.0)
    return {"rn": float(beta[0]), "rn_sigma": float(math.sqrt(max(cov[0, 0], 0.0))),
            "th": float(beta[1]), "th_sigma": float(math.sqrt(max(cov[1, 1], 0.0)))}


def radon_ratio(fo: dict | None, dt: float, fb: dict | None, bg_dt: float) -> dict | None:
    if not fo or not fb or dt <= 0 or bg_dt <= 0 or fb["rn"] <= 5.0 * fb["rn_sigma"]:
        return None
    rate_b = fb["rn"] / bg_dt
    idx = fo["rn"] / dt / rate_b
    sig = math.sqrt((fo["rn_sigma"] / dt / rate_b) ** 2 + (idx * fb["rn_sigma"] / fb["rn"]) ** 2)
    return {"index": idx, "sigma": sig, "hours": dt / 3600.0}


def radon_index(obs: np.ndarray, dt: float, bg: np.ndarray, bg_dt: float, e: np.ndarray, fwhm, eff,
                lines: tuple[dict, dict]) -> dict | None:
    if dt <= 0 or bg_dt <= 0:
        return None
    return radon_ratio(progeny_fit(obs, e, fwhm, eff, lines), dt, progeny_fit(bg, e, fwhm, eff, lines), bg_dt)


def k40_peak(counts: np.ndarray, e_dev: np.ndarray, fwhm_dev: float, center: float) -> dict | None:
    s0 = fwhm_dev / 2.3548
    c = center
    sig = s0
    var = np.maximum(counts, 1.0)
    for _ in range(16):
        pa = peak_area(counts, var, e_dev, 2.0 * sig * 1.1774, c)
        if pa is None or pa["net"] <= 0:
            return None
        lo = (e_dev >= c - 4.5 * sig) & (e_dev < c - 2.6 * sig)
        hi = (e_dev > c + 2.6 * sig) & (e_dev <= c + 4.5 * sig)
        if lo.sum() < 2 or hi.sum() < 2:
            return None
        el, er = float(e_dev[lo].mean()), float(e_dev[hi].mean())
        cl, cr = float(counts[lo].mean()), float(counts[hi].mean())
        win = np.abs(e_dev - c) <= 2.0 * sig
        ew = e_dev[win]
        net = counts[win] - (cl + (cr - cl) * (ew - el) / max(er - el, 1e-9))
        tot = float(net.sum())
        if tot <= 0:
            return None
        c_new = float((ew * net).sum() / tot)
        m2 = float(((ew - c_new) ** 2 * net).sum() / tot)
        a = 2.0
        trunc = 1 - 2 * a * math.exp(-a * a / 2) / math.sqrt(2 * math.pi) / math.erf(a / math.sqrt(2))
        sig_new = math.sqrt(max(m2, 1e-6) / trunc)
        if not (0.3 * s0 < sig_new < 3 * s0) or abs(c_new - center) > 3 * s0:
            return None
        done = abs(sig_new - sig) < 0.002 * sig and abs(c_new - c) < 0.01 * sig
        c, sig = c_new, sig_new
        if done:
            break
    z = pa["net"] / pa["sigma"] if pa["sigma"] > 0 else 0.0
    return {"center": c, "fwhm": sig * 2.3548, "net": pa["net"], "z": z,
            "center_sigma": sig * pa["sigma"] / max(pa["net"], 1.0)}
