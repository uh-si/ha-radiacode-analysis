from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .i18n import T, comma_list, name_of, nums
from .nucdb import NuclideDB

RESOLUTION = {"RC-101": 0.094, "RC-102": 0.094, "RC-103": 0.084, "RC-110": 0.084, "RC-103G": 0.074}
DEFAULT_RESOLUTION = 0.084
CAL_REFS = (1460.8, 2614.5, 1764.5)
MIN_E = 45.0
MAX_E = 2900.0
PB_BAND = (70.0, 90.0)
TOL = 0.4
WIN_FRAC = math.erf(0.6 * 2.355 / math.sqrt(2))


@dataclass
class Spectrum:
    counts: np.ndarray
    duration: float
    a0: float
    a1: float
    a2: float

    @classmethod
    def from_lists(cls, channels, duration, a0, a1, a2) -> "Spectrum":
        c = np.asarray(channels, dtype=float)
        if len(c) > 8:
            c = c[:-1]
        return cls(c, float(duration), float(a0), float(a1), float(a2))

    def energies(self, gain: float = 1.0) -> np.ndarray:
        ch = np.arange(len(self.counts))
        return (self.a0 + self.a1 * ch + self.a2 * ch * ch) * gain


@dataclass
class Result:
    ok: bool
    summary: dict | str = ""
    category: str = "unbekannt"
    gain: float = 1.0
    low: float = 1.0
    cal_source: str = ""
    nuclides: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    peaks: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    basis_hours: float = 0.0
    total_counts: float = 0.0
    background: list | None = None

    def as_dict(self, with_arrays: bool = False) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "background"}
        if with_arrays:
            d["background"] = self.background
        return d


def _nm(n: dict) -> dict:
    return {"de": n["name"], "en": n.get("name_en") or n["name"]}


def snip(y: np.ndarray, widths: np.ndarray) -> np.ndarray:
    v = np.log(np.log(np.sqrt(np.maximum(y, 0) + 1) + 1) + 1)
    for p in range(int(widths.max()), 0, -1):
        left = np.concatenate([np.full(p, v[0]), v[:-p]])
        right = np.concatenate([v[p:], np.full(p, v[-1])])
        m = (left + right) / 2
        v = np.where(widths >= p, np.minimum(v, m), v)
    return (np.exp(np.exp(v) - 1) - 1) ** 2 - 1


def nnls(A: np.ndarray, b: np.ndarray, max_iter: int = 300) -> np.ndarray:
    m, n = A.shape
    x = np.zeros(n); P = np.zeros(n, bool)
    w = A.T @ (b - A @ x)
    for _ in range(max_iter):
        if P.all() or w[~P].max(initial=-1) <= 1e-12:
            break
        j = int(np.argmax(np.where(~P, w, -np.inf))); P[j] = True
        while True:
            z = np.zeros(n)
            z[P] = np.linalg.lstsq(A[:, P], b, rcond=None)[0]
            if (z[P] > 0).all():
                x = z; break
            neg = P & (z <= 0)
            alpha = np.min(x[neg] / (x[neg] - z[neg] + 1e-300))
            x = x + alpha * (z - x)
            P = P & (x > 1e-12)
        w = A.T @ (b - A @ x)
    return x


class Analyzer:
    def __init__(self, db: NuclideDB, model: str | None = None) -> None:
        self.db = db
        self.res662 = RESOLUTION.get((model or "").upper(), DEFAULT_RESOLUTION)

    def fwhm(self, e):
        return self.res662 * 662.0 * np.sqrt(np.maximum(e, 30.0) / 662.0)

    @staticmethod
    def eff(e: float) -> float:
        if e >= 300:
            return (e / 662.0) ** -1.1
        e300 = (300 / 662.0) ** -1.1
        if e >= 120:
            return e300 * (e / 300.0) ** -1.4
        e120 = e300 * (120 / 300.0) ** -1.4
        if e >= 80:
            return e120 * (e / 120.0) ** -0.5
        e80 = e120 * (80 / 120.0) ** -0.5
        return e80 if e >= 50 else e80 * max(e, 1.0) / 50.0

    def find_peaks(self, net: np.ndarray, var: np.ndarray, energies: np.ndarray,
                   threshold: float = 5.0, min_e: float = MIN_E) -> tuple[list[dict], np.ndarray]:
        n = len(net)
        dE = np.gradient(energies)
        sig = np.zeros(n)
        for i in range(8, n - 8):
            s = float(self.fwhm(energies[i]) / 2.355 / max(dE[i], 1e-6))
            r = int(3 * s) + 1
            if i - r < 0 or i + r >= n:
                continue
            k = np.arange(-r, r + 1)
            g = np.exp(-k * k / (2 * s * s))
            g -= g.mean()
            den = math.sqrt(float((g * g * np.maximum(var[i + k], 1.0)).sum()))
            sig[i] = float((g * net[i + k]).sum()) / den if den > 0 else 0.0
        peaks = []
        for i in range(3, n - 3):
            if sig[i] > threshold and sig[i] == sig[i - 3:i + 4].max() and energies[i] > min_e:
                den = sig[i - 1] - 2 * sig[i] + sig[i + 1]
                d = (sig[i - 1] - sig[i + 1]) / (2 * den) if den else 0.0
                e = float(np.interp(i + d, np.arange(n), energies))
                win = np.abs(energies - e) < 0.6 * self.fwhm(e)
                pk = {"channel": float(i + d), "energy": e, "sig": float(sig[i]),
                      "net": float(max(net[win].sum(), 1.0))}
                s2 = 2.2 * float(self.fwhm(energies[i]) / 2.355 / max(dE[i], 1e-6))
                r2 = int(3 * s2) + 1
                if i - r2 >= 0 and i + r2 < n:
                    k2 = np.arange(-r2, r2 + 1)
                    g2 = np.exp(-k2 * k2 / (2 * s2 * s2)); g2 -= g2.mean()
                    den2 = math.sqrt(float((g2 * g2 * np.maximum(var[i + k2], 1.0)).sum()))
                    wide = float((g2 * net[i + k2]).sum()) / den2 if den2 > 0 else 0.0
                    if wide > 1.35 * sig[i]:
                        pk["broad"] = True
                peaks.append(pk)
        peaks.sort(key=lambda p: -p["sig"])
        keep: list[dict] = []
        for p in peaks:
            if all(abs(p["energy"] - q["energy"]) > 0.6 * self.fwhm(p["energy"]) for q in keep):
                keep.append(p)
        keep.sort(key=lambda p: p["energy"])
        return keep, sig

    def gain_correction(self, peaks: list[dict]) -> tuple[float, list]:
        best = (0.0, 1.0, [])
        for f in np.linspace(0.93, 1.07, 561):
            score, used = 0.0, []
            for ref in CAL_REFS:
                cand = [p for p in peaks if abs(p["energy"] * f - ref) < 0.3 * self.fwhm(ref)]
                if cand:
                    p = max(cand, key=lambda q: q["sig"])
                    score += p["sig"]
                    used.append((ref, p))
            if len(used) > len(best[2]) or (len(used) == len(best[2]) and score > best[0]):
                best = (score, float(f), used)
        _, f, used = best
        if len(used) < 2:
            single = []
            for ref in (2614.5,):
                for p in peaks:
                    g = ref / p["energy"]
                    if 0.96 <= g <= 1.04 and p["sig"] >= 20 and abs(p["energy"] * g - ref) < 1e-6:
                        single.append((abs(g - 1), ref, p))
            if not single:
                return 1.0, []
            _, ref, p = min(single, key=lambda x: x[0])
            used = [(ref, p)]
        w = np.array([p["sig"] for _, p in used])
        ratios = np.array([ref / p["energy"] for ref, p in used])
        gain = float((w * ratios).sum() / w.sum())
        return gain, [{"reference": ref, "measured": p["energy"]} for ref, p in used]

    def _set_sum_energy(self, spec: "Spectrum", e_cal: np.ndarray) -> None:
        ch = np.arange(len(e_cal), dtype=float)

        def f(e1: float, e2: float) -> float:
            c = float(np.interp(e1, e_cal, ch)) + float(np.interp(e2, e_cal, ch))
            if c >= ch[-1]:
                return e1 + e2
            return float(np.interp(c, ch, e_cal))
        self._sum_energy = f

    PB_MEAN = 76.64
    LOW_PIVOT = 600.0

    def low_correction(self, peaks: list[dict], gain: float) -> float:
        low = [p for p in peaks if p["energy"] * gain < 150]
        if not low:
            return 1.0
        p = max(low, key=lambda q: q["sig"])
        e = p["energy"] * gain
        if not (68 <= e <= 88) or p["sig"] < 8:
            return 1.0
        f = self.PB_MEAN / e
        return float(f) if 0.94 <= f <= 1.06 else 1.0

    def apply_cal(self, e_dev, gain: float, low: float = 1.0):
        e = np.asarray(e_dev, float) * gain
        if low == 1.0:
            return e
        t = np.clip(np.log(np.maximum(e, 1.0) / self.PB_MEAN) / math.log(self.LOW_PIVOT / self.PB_MEAN), 0.0, 1.0)
        return e * (low + (1.0 - low) * t)

    def search_gain(self, peaks_dev: list[dict], e_dev: np.ndarray, bg: np.ndarray, net: np.ndarray,
                    var: np.ndarray) -> float:
        pk = [p for p in peaks_dev if p["sig"] >= 10 and p["energy"] > 100 and not p.get("artifact")]
        if len(pk) < 2:
            return 1.0
        strongest = max(pk, key=lambda p: p["sig"])
        best = None
        for key in self.db.library:
            lines = sorted(((e, i * self.eff(e)) for e, i in self.db.library_lines(key).items()
                            if 100 < e < MAX_E and i > 0.02), key=lambda x: -x[1])[:3]
            for a in range(len(lines)):
                for b in range(a + 1, len(lines)):
                    l1, l2 = sorted((lines[a][0], lines[b][0]))
                    if l2 - l1 < 1.5 * float(self.fwhm(l2)):
                        continue
                    for i, p1 in enumerate(pk):
                        for p2 in pk[i + 1:]:
                            if abs((p2["energy"] / p1["energy"]) / (l2 / l1) - 1) > 0.012:
                                continue
                            g1, g2 = l1 / p1["energy"], l2 / p2["energy"]
                            if not (0.96 <= g1 <= 1.04 and 0.96 <= g2 <= 1.04):
                                continue
                            if strongest is not p1 and strongest is not p2:
                                continue
                            w = p1["sig"] + p2["sig"]
                            if best is None or w > best[0]:
                                best = (w, (g1 * p1["sig"] + g2 * p2["sig"]) / w)
        if best is None or abs(best[1] - 1.0) < 0.005:
            return 1.0
        return float(best[1])

    def flag_artifacts(self, peaks: list[dict]) -> list[dict]:
        prot = []
        for key, mains in (("K-40", (1460.8,)), ("U-238-Reihe", (351.9, 609.3, 1764.5)),
                           ("Th-232-Reihe", (238.6, 583.2, 2614.5))):
            present = sum(any(abs(p["energy"] - m) < TOL * float(self.fwhm(m)) for p in peaks) for m in mains)
            if key in self.db.library and present >= (1 if len(mains) == 1 else 2):
                prot += [e for e, i in self.db.library_lines(key).items() if i >= 0.1]
        self._protected = prot
        out = [dict(p) for p in peaks]
        strong = [p for p in out if p["sig"] >= 100]
        for i, p in enumerate(strong):
            for r in strong[i:]:
                es = p["energy"] + r["energy"]
                for q in out:
                    if q is p or q is r or q.get("artifact"):
                        continue
                    if abs(q["energy"] - es) < 0.5 * float(self.fwhm(es)) and q["net"] <= 0.05 * min(p["net"], r["net"]):
                        q["artifact"] = T("art.sum", a=p["energy"], b=r["energy"])
        for p in sorted(out, key=lambda q: -q["sig"]):
            e = p["energy"]
            if p.get("artifact") or e < 250:
                continue
            k = 2 * e / 511.0
            back, edge = e / (1 + k), e * k / (1 + k)
            for q in out:
                if q is p or q["sig"] * 2 > p["sig"] or q.get("artifact"):
                    continue
                if any(abs(q["energy"] - pe) < TOL * float(self.fwhm(pe)) for pe in self._protected):
                    continue
                fb = float(self.fwhm(back))
                if back - 0.3 * fb < q["energy"] < back + 0.8 * fb:
                    q["artifact"] = T("art.back", e=e)
                elif edge - 1.5 * float(self.fwhm(edge)) < q["energy"] < edge + 0.3 * float(self.fwhm(edge)):
                    q["artifact"] = T("art.compton", e=e)
                elif e > 1600 and any(abs(q["energy"] - (e - x)) < 0.6 * float(self.fwhm(e - x)) for x in (511.0, 1022.0)):
                    q["artifact"] = T("art.escape", e=e)
        return out

    def _near_natural(self, e: float) -> bool:
        return any(abs(e - pe) < TOL * float(self.fwhm(pe)) for pe in self._protected)

    def identify(self, peaks: list[dict], energies: np.ndarray, continuum: np.ndarray,
                 net: np.ndarray, var: np.ndarray,
                 systematic: float = 0.02, min_e: float = MIN_E, pb_band: bool = True) -> tuple[list, list]:
        fw = self.fwhm
        peaks = self.flag_artifacts(peaks)
        usable = [p for p in peaks if not (pb_band and PB_BAND[0] <= p["energy"] <= PB_BAND[1])]
        in_pb = (lambda e: pb_band and PB_BAND[0] - 5 <= e <= PB_BAND[1] + 5)

        def mda(e: float) -> float:
            w = np.abs(energies - e) < 0.6 * fw(e)
            b = float(continuum[w].sum())
            return 3 * math.sqrt(max(b, 1.0)) + systematic * b

        accepted, rejected, near = [], [], []
        for key, entry in self.db.library.items():
            lines = self.db.library_lines(key)
            exp = sorted(((e, i * self.eff(e)) for e, i in lines.items()
                          if min_e + 10 < e < MAX_E and i > 0.002 and not in_pb(e)), key=lambda x: -x[1])[:12]
            if not exp:
                main = max(lines.items(), key=lambda x: x[1], default=None)
                if main:
                    rejected.append({"key": key, "name": entry["name"], "name_en": entry.get("name_en"),
                                     "group": entry["group"],
                                     "reason": T("rej.below_range", e=main[0], m=min_e + 10)})
                continue
            allw = [(e, i * self.eff(e)) for e, i in lines.items()
                    if min_e < e < MAX_E and i > 0.0005 and not in_pb(e)]

            def w_at(center: float, allw=allw) -> float:
                F = float(fw(center))
                tot = 0.0
                for e2, w2 in allw:
                    d = e2 - center
                    if abs(d) > 2.5 * F:
                        continue
                    s2 = float(fw(e2)) / 2.355 * math.sqrt(2)
                    tot += w2 * 0.5 * (math.erf((0.6 * F - d) / s2) + math.erf((0.6 * F + d) / s2))
                return tot / WIN_FRAC

            found = {}
            for e, _ in exp:
                cand = [p for p in usable if abs(p["energy"] - e) < TOL * float(fw(e))]
                found[e] = min(cand, key=lambda p: abs(p["energy"] - e)) if cand else None
            got, seen_peaks = [], set()
            for e, w in exp:
                if found[e] and id(found[e]) not in seen_peaks and not found[e].get("artifact"):
                    got.append((e, w)); seen_peaks.add(id(found[e]))
            base = {"key": key, "name": entry["name"], "name_en": entry.get("name_en"), "group": entry["group"]}

            def shoulder(e: float) -> bool:
                return any(0.4 * float(fw(e)) <= abs(p["energy"] - e) < 1.2 * float(fw(e)) and p["sig"] >= 8
                           for p in usable)
            if not got:
                rejected.append({**base, "reason": T("rej.no_line", e=exp[0][0])})
                continue
            blended = {e for j, (e, _) in enumerate(exp)
                       if any(abs(e - e2) < float(fw(e)) for e2, _ in exp[:j])} | {e for e, _ in exp if in_pb(e)}
            low_main = next((e for e, _ in exp if e not in blended), exp[0][0])
            high_main = next((e for e, _ in exp if e not in blended and e >= 100), None)
            w_of = dict(exp)
            main_line = high_main if high_main is not None and w_of[low_main] < 3 * w_of[high_main] else low_main
            if not found[main_line] and shoulder(main_line):
                subs = [(e, w) for e, w in got if e >= 100 and w >= 0.3 * w_of[main_line]]
                if subs:
                    main_line = max(subs, key=lambda x: x[1])[0]
                    base["shoulder_main"] = True
            if not found[main_line]:
                rejected.append({**base, "reason": T("rej.main_missing", e=main_line)})
                continue
            if pb_band and main_line < 95:
                high = sum(p["net"] for p in peaks if p["energy"] >= 150 and not p.get("artifact"))
                if found[main_line]["net"] < 2 * high:
                    rejected.append({**base, "reason": T("rej.xray", e=main_line)})
                    continue
            if found[main_line].get("artifact"):
                rejected.append({**base, "reason": T("rej.artifact", e=main_line, art=found[main_line]["artifact"])})
                continue
            s_main = found[main_line]["net"] / max(w_at(found[main_line]["energy"]), 1e-12)
            scales = sorted(found[e]["net"] / max(w_at(found[e]["energy"]), 1e-12) for e, w in got)
            scale = min(s_main, scales[len(scales) // 2])
            weak, foreign = set(), set()
            for e, w in got:
                if e == main_line:
                    continue
                pred = s_main * w_at(found[e]["energy"])
                if 150 <= e <= 2000 and main_line >= 150 and found[e]["net"] < 0.25 * pred:
                    weak.add(e)
                elif found[e]["net"] > 10 * pred + 3 * math.sqrt(found[e]["net"]):
                    foreign.add(e)
            got = [(e, w) for e, w in got if e not in weak and e not in foreign]
            for e in weak:
                found[e] = None
            got_es = {e for e, _ in got}
            det = [(e, w) for e, w in exp if e in got_es or
                   (not found[e] and e not in blended and e >= 100 and not shoulder(e)
                    and scale * w_at(e) > 5 * mda(e))]
            miss = [e for e, _ in det if not found[e]]
            zmax = max(found[e]["sig"] for e, _ in got)
            top2 = [e for e, _ in det if e >= 100][:2]
            if any(e in miss for e in top2) and len(top2) >= 2:
                gone = [m for m in miss if m in top2]
                rejected.append({**base, "reason": T("rej.top2_missing", n=len(gone), lines=nums(gone))})
                near.append(key)
                continue
            if miss and len(miss) >= len(det) / 2:
                rejected.append({**base, "reason": T("rej.expected_missing", n=len(miss), lines=nums(miss))})
                near.append(key)
                continue
            if len(got) == 1 and len(det) > 1:
                rejected.append({**base, "reason": T("rej.single_line", e=got[0][0])})
                near.append(key)
                continue
            if pb_band and not any(e >= 100 for e, _ in got):
                inside = sum(i * self.eff(e) for e, i in lines.items() if in_pb(e) and min_e < e < MAX_E)
                total = sum(i * self.eff(e) for e, i in lines.items() if min_e < e < MAX_E)
                if total > 0 and inside >= 0.4 * total:
                    rejected.append({**base, "reason": T("rej.pb_band")})
                    continue
            if pb_band and len(got) == 1 and main_line < 100 and found[main_line]["sig"] < 20:
                rejected.append({**base, "reason": T("rej.weak_low", e=main_line)})
                continue
            if len(got) == 1 and main_line < 200:
                rest = sum(p["net"] for p in usable if p["energy"] >= 200 and not p.get("artifact")
                           and p is not found[main_line])
                if found[main_line]["net"] < 0.25 * rest:
                    rejected.append({**base, "reason": T("rej.small_low", e=main_line)})
                    continue
            conf = (len(det) - len(miss)) / len(det)
            accepted.append({**base, "src": entry.get("src", ""), "src_en": entry.get("src_en", ""), "parent": entry.get("parent"),
                             "lines_found": [round(e, 1) for e, _ in got],
                             "lines_expected": [round(e, 1) for e, _ in det],
                             "lines_missing": [round(e, 1) for e in miss],
                             "confidence": round(conf, 2), "sig": round(zmax, 1)})
        keys = {a["key"]: a for a in accepted}
        variants = [a for a in accepted if self.db.library[a["key"]].get("variant_of") in keys]
        accepted = [a for a in accepted if a not in variants]
        nuisance = ["K-40", "U-238-Reihe", "Th-232-Reihe"] if pb_band else []
        top = sorted((p for p in peaks if p["sig"] >= 100 and not p.get("artifact")), key=lambda p: -p["sig"])[:4]
        spec = []
        for i, p in enumerate(top):
            for q in top[i:]:
                e2 = p["energy"] + q["energy"]
                if e2 >= MAX_E:
                    continue
                ech = self._sum_energy(p["energy"], q["energy"]) if hasattr(self, "_sum_energy") else e2
                c = 0.5 * (e2 + ech)
                width = math.sqrt(float(self.fwhm(c)) ** 2 + (ech - e2) ** 2)
                spec.append((c, width, (1.0 if p is q else 2.0) * p["net"] * q["net"]))
        self._sum_spec = spec
        sum_keys = ["Summen"] if spec else []
        sel = self.fit_select([a["key"] for a in accepted] + nuisance + sum_keys, energies, net, var, min_e, pb_band,
                              artifacts=[p["energy"] for p in peaks if p.get("artifact")],
                              alt_keys=[k for k in near if not self.db.library[k].get("variant_of")],
                              keep_always=tuple(sum_keys))
        sum_model = np.zeros_like(energies)
        for k in sum_keys:
            r_ = sel.pop(k, None)
            if r_ is not None:
                sum_model = sum_model + r_["model"]
        for a in accepted:
            if a["key"] not in sel or len(a["lines_found"]) != 1:
                continue
            pk = min(usable, key=lambda p: abs(p["energy"] - a["lines_found"][0]))
            for k2, ent2 in self.db.library.items():
                if k2 == a["key"] or k2 in sel or ent2.get("variant_of") or k2 in sel[a["key"]]["alternatives"]:
                    continue
                if self._ratio_ok(k2, pk, energies, net, var, continuum, systematic, min_e, in_pb):
                    sel[a["key"]]["alternatives"].append(k2)
        H = self._highpass(energies)
        net_h = H @ net
        for k in sel:
            sel[k]["model_h"] = H @ sel[k]["model"]
        sum_model_h = H @ sum_model
        strong_first = sorted(sel, key=lambda k: -sel[k]["delta_chi2"])
        acc_by_key = {a["key"]: a for a in accepted}
        for i, kx in enumerate(strong_first):
            ax = acc_by_key.get(kx)
            if ax is None:
                continue
            for ky in strong_first[:i]:
                if ky not in sel:
                    continue
                ty = sel[ky]["model_h"]
                def share(e_line):
                    pk = min(usable, key=lambda p: abs(p["energy"] - e_line))
                    win = np.abs(energies - pk["energy"]) < 0.6 * fw(pk["energy"])
                    return float(ty[win].sum()) / max(float(net_h[win].sum()), 1e-9)
                need_share = 0.25 if len(ax["lines_found"]) == 1 else 0.5
                if all(share(e) >= need_share for e in ax["lines_found"]):
                    if sel[kx]["delta_chi2"] >= 0.5 * sel[ky]["delta_chi2"]:
                        sel[ky]["alternatives"].append(kx)
                    else:
                        rejected.append({"key": kx, "name": ax["name"], "name_en": ax.get("name_en"), "group": ax["group"],
                                         "reason": T("rej.belongs_to", n=len(ax["lines_found"]),
                                                     name=name_of(self.db.library[ky]))})
                    sel.pop(kx)
                    break
            if kx in sel:
                stronger = [ky for ky in strong_first[:i] if ky in sel]
                others = sum((sel[ky]["model_h"] for ky in stronger), sum_model_h)

                def excess(e_line):
                    pk = min(usable, key=lambda p: abs(p["energy"] - e_line))
                    win = np.abs(energies - pk["energy"]) < 0.6 * fw(pk["energy"])
                    return float(net_h[win].sum()) > 2.0 * float(others[win].sum())
                if stronger and not any(excess(e) for e in ax["lines_found"]):
                    w0 = np.abs(energies - ax["lines_found"][0]) < fw(ax["lines_found"][0])
                    main_y = max(stronger, key=lambda q: float(sel[q]["model_h"][w0].sum()))
                    rejected.append({"key": kx, "name": ax["name"], "name_en": ax.get("name_en"), "group": ax["group"],
                                     "reason": T("rej.coincides", n=len(ax["lines_found"]),
                                                 name=name_of(self.db.library[main_y]))})
                    sel.pop(kx)
            if kx in sel and len(ax["lines_found"]) == 1 and ax["lines_found"][0] < 120:
                def peak_of(e_line):
                    return min(usable, key=lambda p: abs(p["energy"] - e_line))
                pk_x = peak_of(ax["lines_found"][0])
                owner = next((ky for ky in strong_first[:i] if ky in sel and ky in acc_by_key
                              and len(acc_by_key[ky]["lines_found"]) >= 2
                              and any(peak_of(e) is pk_x for e in acc_by_key[ky]["lines_found"])), None)
                if owner:
                    rejected.append({"key": kx, "name": ax["name"], "name_en": ax.get("name_en"), "group": ax["group"],
                                     "reason": T("rej.shared_line", e=pk_x["energy"], name=name_of(self.db.library[owner]))})
                    sel.pop(kx)
        if not hasattr(self, "_natural_lines"):
            self._natural_lines = sorted({e for k in ("U-238-Reihe", "Th-232-Reihe", "K-40") if k in self.db.library
                                          for e, i in self.db.library_lines(k).items() if i >= 0.05 and e >= 100})
        for a in accepted:
            if a["group"] == "natürlich" or a["key"] not in sel:
                continue
            on_nat = all(any(abs(e - n) < TOL * float(fw(n)) for n in self._natural_lines) for e in a["lines_found"])
            if on_nat and sel[a["key"]]["z"] < 10:
                rejected.append({"key": a["key"], "name": a["name"], "name_en": a.get("name_en"), "group": a["group"],
                                 "reason": T("rej.on_natural", n=len(a["lines_found"]))})
                sel.pop(a["key"])
        for a in accepted:
            if a.get("shoulder_main") and a["key"] in sel and sel[a["key"]]["delta_chi2"] < 100:
                rejected.append({"key": a["key"], "name": a["name"], "name_en": a.get("name_en"), "group": a["group"],
                                 "reason": T("rej.shoulder")})
                sel.pop(a["key"])
        merged = []
        for a in accepted:
            a.pop("shoulder_main", None)
            r = sel.get(a["key"])
            if not r:
                rejected.append({"key": a["key"], "name": a["name"], "name_en": a.get("name_en"), "group": a["group"],
                                 "reason": T("rej.no_better")})
                continue
            a["fit_sigma"] = round(r["z"], 1)
            a["level"] = ("sicher" if r["z"] >= 10 and a["confidence"] >= 0.99 and not r.get("alternatives")
                          else "wahrscheinlich")
            a["also"] = [name_of(self.db.library[v["key"]]) for v in variants
                         if self.db.library[v["key"]]["variant_of"] == a["key"]]
            a["also"] += [name_of(self.db.library[k]) for k in r.get("alternatives", [])
                          if name_of(self.db.library[k]) not in a["also"]]
            if not a["also"]:
                a.pop("also")
            merged.append(a)
        for v in variants:
            if self.db.library[v["key"]]["variant_of"] not in {m["key"] for m in merged}:
                rejected.append({"key": v["key"], "name": v["name"], "name_en": v.get("name_en"), "group": v["group"],
                                 "reason": T("rej.u238_part")})
        merged.sort(key=lambda a: -a.get("fit_sigma", 0))
        return merged, rejected

    def _ratio_ok(self, key: str, pk: dict, energies: np.ndarray, net: np.ndarray, var: np.ndarray,
                  continuum: np.ndarray, systematic: float, min_e: float, in_pb) -> bool:
        lines = [(e, i * self.eff(e)) for e, i in self.db.library_lines(key).items()
                 if min_e < e < MAX_E and i > 0.0005 and not in_pb(e)]
        if not lines:
            return False

        def w_at(center: float) -> float:
            F = float(self.fwhm(center))
            tot = 0.0
            for e2, w2 in lines:
                d = e2 - center
                if abs(d) < 2.5 * F:
                    s2 = float(self.fwhm(e2)) / 2.355 * math.sqrt(2)
                    tot += w2 * 0.5 * (math.erf((0.6 * F - d) / s2) + math.erf((0.6 * F + d) / s2))
            return tot / WIN_FRAC

        e0 = pk["energy"]
        on = [(e, w) for e, w in lines if abs(e - e0) < TOL * float(self.fwhm(e))]
        if not on:
            return False
        w0 = w_at(e0)
        if max(w for _, w in on) < 0.3 * max(w for _, w in lines):
            return False
        s = pk["net"] / max(w0, 1e-12)
        done = []
        for e, w in sorted(lines, key=lambda x: -x[1]):
            if e < 100 or abs(e - e0) < 1.0 * float(self.fwhm(e)) or any(abs(e - d) < 0.6 * float(self.fwhm(e)) for d in done):
                continue
            done.append(e)
            win = np.abs(energies - e) < 0.6 * self.fwhm(e)
            low = s * w_at(e) * (0.4 if e < 200 and e < e0 else 0.6)
            meas = float(net[win].sum())
            b = float(continuum[win].sum())
            sig = math.sqrt(float(var[win].sum()) + (systematic * b) ** 2)
            if low - meas > 5 * sig:
                return False
        return True

    BAND_CENTERS = (math.log(120.0), math.log(450.0), math.log(1500.0))
    BAND_SIGMA = 0.4

    def components(self, key: str, energies: np.ndarray, min_e: float, pb_band: bool) -> list[np.ndarray]:
        if key == "Summen":
            g = np.zeros_like(energies)
            dE = np.gradient(energies)
            tot = sum(w for _, _, w in self._sum_spec) or 1.0
            for e, width, w in self._sum_spec:
                sg = width / 2.355
                g += (w / tot) * np.exp(-(energies - e) ** 2 / (2 * sg * sg)) * dE / (sg * 2.5066)
            return [np.zeros_like(energies), g, np.zeros_like(energies)]
        return self._components(key, energies, min_e, pb_band)

    def _components(self, key: str, energies: np.ndarray, min_e: float, pb_band: bool) -> list[np.ndarray]:
        dE = np.gradient(energies)
        comps = [np.zeros_like(energies) for _ in range(3)]
        c0, c1, c2 = self.BAND_CENTERS
        for e, i in self.db.library_lines(key).items():
            if i < 0.002 or e < min_e or e > MAX_E or (pb_band and PB_BAND[0] - 5 <= e <= PB_BAND[1] + 5):
                continue
            sg = float(self.fwhm(e)) / 2.355
            g = i * self.eff(e) * np.exp(-(energies - e) ** 2 / (2 * sg * sg)) * dE / (sg * 2.5066)
            x = math.log(e)
            if x <= c0:
                w = (1.0, 0.0, 0.0)
            elif x >= c2:
                w = (0.0, 0.0, 1.0)
            elif x <= c1:
                t = (x - c0) / (c1 - c0); w = (1 - t, t, 0.0)
            else:
                t = (x - c1) / (c2 - c1); w = (0.0, 1 - t, t)
            for j in range(3):
                if w[j]:
                    comps[j] += w[j] * g
        return comps

    def template(self, key: str, energies: np.ndarray, min_e: float, pb_band: bool) -> np.ndarray:
        return sum(self.components(key, energies, min_e, pb_band))

    def fit_select(self, keys: list[str], energies: np.ndarray, net: np.ndarray, var: np.ndarray,
                   min_e: float, pb_band: bool, keep_always: tuple = (), threshold: float = 25.0,
                   artifacts: list | None = None, alt_keys: list | None = None) -> dict:
        keys = list(dict.fromkeys(keys))
        if not keys:
            return {}
        rng = (energies > min_e) & (energies < MAX_E)
        if pb_band:
            rng &= ~((energies > PB_BAND[0] - 8) & (energies < PB_BAND[1] + 8))
        alt_keys = [k for k in (alt_keys or []) if k not in keys]
        H = self._highpass(energies)
        full = {k: self.components(k, energies, min_e, pb_band) for k in keys + alt_keys}
        C = {}
        for k, comps in full.items():
            tot = sum(float(c[rng].sum()) for c in comps)
            C[k] = [(j, (H @ c)[rng]) for j, c in enumerate(comps) if tot > 0 and c[rng].sum() > 1e-4 * tot]
        T = {k: (sum(c for _, c in v) if v else np.zeros(int(rng.sum()))) for k, v in C.items()}
        y = (H @ net)[rng]
        ysm = np.convolve(np.maximum(net, 0.0), np.ones(3) / 3, mode="same")[rng]
        vv = np.maximum(var[rng], 1.0) + (0.10 * ysm) ** 2
        for a in artifacts or []:
            art = (np.abs(energies - a) < 0.8 * self.fwhm(a))[rng]
            vv[art] += (0.5 * ysm[art]) ** 2
        wgt = 1 / np.sqrt(vv)

        def fit(ks):
            if not ks:
                return {}, float((y * y / vv).sum()), {}
            x0 = nnls(np.array([T[k] for k in ks]).T * wgt[:, None], y * wgt)
            xbar = dict(zip(ks, x0))
            cols, owner = [], []
            for k in ks:
                if xbar[k] <= 0:
                    continue
                for j, c in C[k]:
                    cols.append(c); owner.append(k)
            if not cols:
                return {k: 0.0 for k in ks}, float((y * y / vv).sum()), {}
            A = np.array(cols).T
            rows = []
            for k in set(owner):
                idx = [i for i, o in enumerate(owner) if o == k]
                for a_, b_ in zip(idx[:-1], idx[1:]):
                    r = np.zeros(len(cols))
                    r[a_], r[b_] = 1 / (self.BAND_SIGMA * xbar[k]), -1 / (self.BAND_SIGMA * xbar[k])
                    rows.append(r)
            M = A * wgt[:, None]
            b = y * wgt
            if rows:
                M = np.vstack([M, np.array(rows)]); b = np.concatenate([b, np.zeros(len(rows))])
            lo = np.array([0.4 * xbar[o] for o in owner]); hi = np.array([2.5 * xbar[o] for o in owner])
            multi = np.array([sum(1 for q in owner if q == o) > 1 for o in owner])
            fixed = np.zeros(len(cols), bool); val = np.zeros(len(cols))
            for _ in range(4):
                free = ~fixed
                xf = nnls(M[:, free], b - M[:, fixed] @ val[fixed]) if free.any() else np.zeros(0)
                x = val.copy(); x[free] = xf
                bad = multi & ~fixed & ((x < lo) | (x > hi))
                if not bad.any():
                    break
                fixed |= bad; val[bad] = np.clip(x[bad], lo[bad], hi[bad])
            chi = float(((M @ x - b) ** 2).sum())
            models, amps = {}, {k: 0.0 for k in ks}
            for i, k in enumerate(owner):
                models[k] = models.get(k, 0) + x[i] * cols[i]
            for k in ks:
                if k in models:
                    amps[k] = float(np.abs(models[k]).sum() / max(np.abs(T[k]).sum(), 1e-30))
            return amps, chi, models

        active = [k for k in keys if np.abs(T[k]).sum() > 0]
        while True:
            amps, chi, models = fit(active)
            if not active:
                self._last_fit = (chi, {}, rng, y, vv)
                return {}
            zero = [k for k in active if amps.get(k, 0) <= 0 and k not in keep_always]
            if any(amps.get(k, 0) <= 0 for k in keep_always if k in active):
                active = [k for k in active if not (k in keep_always and amps.get(k, 0) <= 0)]
                continue
            if zero:
                active = [k for k in active if k not in zero]
                continue
            deltas = {}
            for k in active:
                if k in keep_always:
                    continue
                _, chi_k, _ = fit([q for q in active if q != k])
                deltas[k] = chi_k - chi
            if not deltas:
                break
            need = {}
            for k in deltas:
                own = models.get(k, 0)
                others = sum(models[q] for q in active if q != k and q in models)
                if np.ndim(own) and np.ndim(others):
                    own_p, oth_p = np.maximum(own, 0), np.maximum(others, 0)
                    uniq = float(np.maximum(own_p - oth_p, 0).sum() / max(own_p.sum(), 1e-9))
                else:
                    uniq = 1.0
                need[k] = threshold if uniq >= 0.5 else 4 * threshold
            worst = min(deltas, key=lambda k: deltas[k] / need[k])
            if deltas[worst] >= need[worst]:
                break
            active.remove(worst)
        amps, chi, models = fit(active)
        self._last_fit = (chi, {k: models.get(k) for k in active}, rng, y, vv)
        out = {}
        chi_wo = {}
        for k in active:
            _, chi_k, _ = fit([q for q in active if q != k])
            chi_wo[k] = chi_k
            ty = self._fitted_full(k, full[k], C[k], models[k]) if k in models else np.zeros_like(energies)
            out[k] = {"amplitude": amps.get(k, 0.0), "delta_chi2": float(chi_k - chi),
                      "z": float(math.sqrt(max(chi_k - chi, 0.0))), "alternatives": [], "model": ty}
        for e_key in keys + alt_keys:
            if e_key in active or e_key in keep_always or not np.abs(T[e_key]).sum() > 0:
                continue
            for k in active:
                if k in keep_always:
                    continue
                _, chi_swap, _ = fit([q for q in active if q != k] + [e_key])
                if chi_swap <= chi + threshold and chi_wo[k] - chi_swap >= 0.5 * (chi_wo[k] - chi):
                    out[k]["alternatives"].append(e_key)
        return out

    HP_FACTOR = 2.0

    def _highpass(self, energies: np.ndarray) -> np.ndarray:
        key = (len(energies), float(energies[1]), float(energies[-1]))
        if getattr(self, "_hp_key", None) == key:
            return self._hp
        n = len(energies)
        dE = np.gradient(energies)
        ch = np.arange(n)
        sig = np.maximum(self.HP_FACTOR * self.fwhm(energies) / 2.355 / np.maximum(dE, 1e-6), 1.0)
        S = np.exp(-((ch[None, :] - ch[:, None]) ** 2) / (2 * sig[:, None] ** 2))
        S /= S.sum(axis=1, keepdims=True)
        self._hp_key, self._hp = key, np.eye(n) - S
        return self._hp

    @staticmethod
    def _fitted_full(key, comps_full, comps_rng, model_rng) -> np.ndarray:
        A = np.array([c for _, c in comps_rng]).T
        x, *_ = np.linalg.lstsq(A, model_rng, rcond=None)
        return sum(xi * comps_full[j] for xi, (j, _) in zip(x, comps_rng))

    def analyze(self, spec: Spectrum, gain: float | None = None, low: float | None = None) -> Result:
        c = spec.counts
        if c.sum() < 2000 or spec.duration <= 0:
            return Result(ok=False, summary=T("sum.too_few"))
        e_dev = spec.energies()
        dE = np.gradient(e_dev)
        widths = np.clip((1.5 * self.fwhm(e_dev) / np.maximum(dE, 1e-6)).astype(int), 2, 60)
        bg = snip(c, widths)
        net = c - bg
        var = np.maximum(c, 1.0) + (0.01 * c) ** 2
        peaks_dev, _ = self.find_peaks(net, var, e_dev)
        cal = []
        searched = False
        cal_source = "vorgegeben" if gain is not None else "keine"
        if gain is None:
            gain, cal = self.gain_correction(peaks_dev)
            if low is None:
                low = self.low_correction(peaks_dev, gain) if len(cal) >= 2 else 1.0
            if cal:
                cal_source = "Bezugslinien"
            else:
                gain = self.search_gain(peaks_dev, e_dev, bg, net, var)
                searched = abs(gain - 1.0) > 0.004
                cal_source = "Linienpaar" if searched else "keine"
        low = 1.0 if low is None else low
        e = self.apply_cal(e_dev, gain, low)
        for p in peaks_dev:
            p["energy"] = float(self.apply_cal(p["energy"], gain, low))
        self._set_sum_energy(spec, e)
        nuclides, rejected = self.identify(peaks_dev, e, bg, net, var, pb_band=True)
        notes = []
        if searched:
            notes.append(T("note.gain_searched", g=(gain - 1) * 100))
        elif abs(gain - 1) > 0.005:
            notes.append(T("note.gain", g=(gain - 1) * 100))
        if abs(low - 1) > 0.005:
            notes.append(T("note.low", l=(low - 1) * 100))
        if any(PB_BAND[0] <= p["energy"] <= PB_BAND[1] for p in peaks_dev):
            notes.append(T("note.pb"))
        artificial = [n for n in nuclides if n["group"] != "natürlich"]
        if artificial:
            cat, summary = "künstlich", T("sum.found", names=comma_list([_nm(n) for n in artificial]))
        elif nuclides:
            cat, summary = "natürlich", T("sum.natural")
        else:
            cat, summary = "keine", T("sum.none")
        return Result(ok=True, summary=summary, category=cat, gain=round(gain, 5), low=round(low, 5),
                      cal_source=cal_source,
                      nuclides=nuclides, rejected=rejected,
                      peaks=self._peak_rows(peaks_dev, nuclides, spec.duration, True),
                      notes=notes, basis_hours=round(spec.duration / 3600, 2),
                      total_counts=float(c.sum()), background=[round(float(x), 1) for x in bg])

    @staticmethod
    def _transmission(sample: np.ndarray, expected: np.ndarray, e_dev: np.ndarray) -> np.ndarray | None:
        edges = np.geomspace(40.0, 2800.0, 37)
        idx = np.digitize(e_dev, edges) - 1
        ok = (idx >= 0) & (idx < len(edges) - 1)
        sb = np.bincount(idx[ok], weights=sample[ok], minlength=len(edges) - 1)
        bb = np.bincount(idx[ok], weights=expected[ok], minlength=len(edges) - 1)
        ec = np.sqrt(edges[:-1] * edges[1:])
        use = bb > 25
        if use.sum() < 12:
            return None
        f = np.linspace(0.3, 1.0, 71)[:, None, None]
        m = np.linspace(0.0, 3.0, 61)[None, :, None]
        shape = (100.0 / ec) ** 1.2
        model = f * np.exp(-m * shape[None, None, :]) * bb[None, None, :]
        keep = use.copy()
        best = (1.0, 0.0)
        for _ in range(4):
            var = np.maximum(sb, 1.0) + bb
            chi = (((sb - model) ** 2) / var)[:, :, keep].sum(axis=2)
            i, j = np.unravel_index(int(np.argmin(chi)), chi.shape)
            best = (float(f[i, 0, 0]), float(m[0, j, 0]))
            a = best[0] * np.exp(-best[1] * shape)
            z = (sb - a * bb) / np.sqrt(var)
            new = use & (z < 3.0)
            if new.sum() < 12 or np.array_equal(new, keep):
                break
            keep = new
        var = np.maximum(sb, 1.0) + bb
        a = best[0] * np.exp(-best[1] * shape)
        chi_best = float((((sb - a * bb) ** 2) / var)[keep].sum())
        chi_one = float((((sb - bb) ** 2) / var)[keep].sum())
        if chi_one - chi_best < 16.0 or a.min() > 0.97:
            return None
        return best[0] * np.exp(-best[1] * (100.0 / np.maximum(e_dev, 30.0)) ** 1.2)

    def analyze_difference(self, sample: Spectrum, background: Spectrum, gain: float = 1.0,
                           low: float = 1.0) -> Result:
        if sample.duration <= 0 or background.duration <= 0:
            return Result(ok=False, summary=T("sum.no_data"))
        k = sample.duration / background.duration
        e_dev = sample.energies()
        trans = self._transmission(sample.counts, background.counts * k, e_dev)
        kk = k * trans if trans is not None else k
        d = sample.counts - background.counts * kk
        var = np.maximum(sample.counts, 1.0) + np.maximum(background.counts, 1.0) * k * kk
        dE = np.gradient(e_dev)
        widths = np.clip((1.5 * self.fwhm(e_dev) / np.maximum(dE, 1e-6)).astype(int), 2, 60)
        base = snip(np.maximum(d, 0) + 1, widths) - 1
        net = d - base
        peaks, _ = self.find_peaks(net, var, e_dev, threshold=4.0, min_e=45.0)
        for p in peaks:
            p["energy"] = float(self.apply_cal(p["energy"], gain, low))
        e = self.apply_cal(e_dev, gain, low)
        self._set_sum_energy(sample, e)
        nuclides, rejected = self.identify(peaks, e, np.maximum(base, 0) + background.counts * kk, net, var,
                                           systematic=0.0, min_e=45.0, pb_band=False)
        excess = (sample.counts.sum() / sample.duration) / max(background.counts.sum() / background.duration, 1e-9) - 1
        if nuclides:
            summary = T("sum.above_bg", names=comma_list([_nm(n) for n in nuclides]))
            cat = "künstlich" if any(n["group"] != "natürlich" for n in nuclides) else "natürlich"
        else:
            summary, cat = T("sum.nothing_above"), "keine"
        return Result(ok=True, summary=summary, category=cat, gain=gain, low=low, nuclides=nuclides,
                      rejected=rejected, notes=[T("note.excess", x=excess * 100)] + (
                          [T("note.shielded", x=(1 - float(trans[e_dev > 45].min())) * 100)] if trans is not None else []),
                      peaks=self._peak_rows(peaks, nuclides, sample.duration, False),
                      basis_hours=round(sample.duration / 3600, 3), total_counts=float(sample.counts.sum()))

    def _peak_rows(self, peaks: list[dict], nuclides: list[dict], duration: float, pb_band: bool) -> list[dict]:
        out = []
        for p in self.flag_artifacts(peaks):
            e = p["energy"]
            names = [_nm(n) for n in nuclides
                     if any(abs(e - x) < TOL * float(self.fwhm(x)) for x in n.get("lines_found", []))]
            note = p.get("artifact")
            if not note and pb_band and PB_BAND[0] - 5 <= e <= PB_BAND[1] + 5:
                note = T("peak.pb")
            out.append({"energy": round(e, 1), "sig": round(p["sig"], 1), "net": round(p["net"]),
                        "cps": round(p["net"] / duration, 5) if duration else None,
                        "artifact": p.get("artifact"), "note": note, "assigned": names})
        return out

    def check_nuclide(self, sym: str, peaks: list[dict]) -> dict:
        lines = self.db.chain_lines(sym)
        exp = sorted(((e, i * self.eff(e)) for e, i in lines.items() if 120 < e < MAX_E and i > 0.005),
                     key=lambda x: -x[1])[:6]
        if not exp:
            return {"status": "unbekannt", "reason": T("chk.no_line_in_range")}
        hit = [e for e, _ in exp if any(abs(p["energy"] - e) < TOL * float(self.fwhm(e)) and not p.get("artifact") for p in peaks)]
        miss = [e for e, _ in exp[:3] if e not in hit]
        if hit and not miss:
            return {"status": "passt", "found": hit}
        if hit:
            return {"status": "ausgeschlossen", "reason": T("chk.missing", n=len(miss), lines=nums(miss)), "found": hit}
        return {"status": "ausgeschlossen", "reason": T("chk.none", e=exp[0][0])}
