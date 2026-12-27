from __future__ import annotations

import csv
import io
import json
import re
import struct
import zipfile
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree as ET

from .i18n import T, pick

FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)


class ImportError_(ValueError):

    def __init__(self, key: str) -> None:
        self.txt = T(key)
        super().__init__(pick(self.txt))


def filetime(v: int) -> datetime:
    return FILETIME_EPOCH + timedelta(microseconds=int(v) // 10)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _spectrum(name, counts, duration, cal, serial=None, start=None, kind="spectrum") -> dict:
    a = (list(cal) + [0.0, 0.0, 0.0])[:3]
    return {"type": kind, "name": name or "", "serial": serial or "", "start": _iso(start),
            "duration": float(duration or 0), "a0": float(a[0]), "a1": float(a[1]), "a2": float(a[2]),
            "counts": [int(x) for x in counts]}


def parse_xml(data: bytes) -> list[dict]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as err:
        raise ImportError_("imp.xml_bad") from err
    if root.tag.split("}")[-1] != "ResultDataFile":
        raise ImportError_("imp.not_rc_xml")
    out: list[dict] = []
    for rd in root.iter("ResultData"):
        start = None
        st = rd.findtext("StartTime")
        if st:
            try:
                start = datetime.fromisoformat(st.strip())
            except ValueError:
                start = None
        device = rd.findtext("DeviceConfigReference/Name") or ""
        for tag, kind in (("EnergySpectrum", "spectrum"), ("BackgroundEnergySpectrum", "background")):
            es = rd.find(tag)
            if es is None or es.find("Spectrum") is None:
                continue
            counts = [int(float(d.text)) for d in es.find("Spectrum").iter("DataPoint") if d.text]
            if not counts:
                continue
            cal = [float(c.text) for c in es.iter("Coefficient") if c.text]
            if len(cal) < 2:
                raise ImportError_("imp.no_cal")
            sp = _spectrum(es.findtext("SpectrumName"), counts, float(es.findtext("MeasurementTime") or 0),
                           cal, es.findtext("SerialNumber") or device, start if kind == "spectrum" else None, kind)
            out.append(sp)
    if not out:
        raise ImportError_("imp.no_spectrum")
    return out


def parse_csv(data: bytes, filename: str = "") -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    dialect = ";" if text.count(";") > text.count(",") else ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=dialect) if r]
    counts: dict[int, int] = {}
    for r in rows:
        try:
            ch, n = int(float(r[0])), int(float(r[1]))
        except (ValueError, IndexError):
            continue
        counts[ch] = n
    if not counts:
        raise ImportError_("imp.csv_pairs")
    size = 1024 if max(counts) < 1024 else max(counts) + 1
    m = re.search(r"_(\d+)s\.csv$", filename or "")
    duration = float(m.group(1)) if m else 0.0
    sp = _spectrum(filename, [counts.get(i, 0) for i in range(size)], duration, (0, 0, 0))
    sp["needs_calibration"] = True
    sp["notes"] = [T("imp.note_csv")]
    if not duration:
        sp["notes"].append(T("imp.note_csv_time"))
    return [sp]


def parse_rcspg(data: bytes) -> list[dict]:
    lines = data.decode("utf-8", errors="replace").splitlines()
    if not lines or not lines[0].startswith("Spectrogram:"):
        raise ImportError_("imp.no_spg_head")
    head = dict(x.split(": ", 1) for x in lines[0].split("\t") if ": " in x)
    if len(lines) < 2 or not lines[1].startswith("Spectrum:"):
        raise ImportError_("imp.spg_no_total")
    raw = bytes.fromhex(lines[1][len("Spectrum:"):].replace(" ", "").strip())
    nch = (len(raw) - 16) // 4
    vals = struct.unpack(f"<I3f{nch}I", raw[:16 + 4 * nch])
    cal = vals[1:4]
    channels = int(head.get("Channels", nch) or nch)
    samples = []
    for ln in lines[2:]:
        parts = ln.split()
        if len(parts) < 2:
            continue
        nums = [int(x) for x in parts]
        cnt = nums[2:] + [0] * max(0, channels - len(nums) + 2)
        samples.append({"t": _iso(filetime(nums[0])), "dt": nums[1], "counts": cnt[:channels]})
    if not samples:
        raise ImportError_("imp.spg_empty")
    total = [sum(s["counts"][i] for s in samples) for i in range(channels)]
    start = filetime(int(head["Timestamp"])) if head.get("Timestamp") else None
    dur = sum(s["dt"] for s in samples)
    spg = {"type": "spectrogram", "name": head.get("Spectrogram", ""), "serial": head.get("Device serial", ""),
           "start": _iso(start), "duration": float(dur), "a0": cal[0], "a1": cal[1], "a2": cal[2],
           "counts": total, "samples": samples, "comment": head.get("Comment", "")}
    return [spg]


def _find_spectra(obj, out, depth=0):
    if depth > 6:
        return
    if isinstance(obj, dict):
        ch = obj.get("channels") or obj.get("counts") or obj.get("spectrum")
        if isinstance(ch, list) and len(ch) >= 64 and all(isinstance(v, (int, float)) for v in ch[:64]):
            out.append(obj)
            return
        for v in obj.values():
            _find_spectra(v, out, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            _find_spectra(v, out, depth + 1)


def _cal_of(o) -> tuple[float, float, float]:
    c = o.get("calibration") or o.get("energyCalibration") or {}
    if isinstance(c, dict):
        vals = [c.get(k) for k in ("a", "b", "c")] if "a" in c else [c.get(k) for k in ("a0", "a1", "a2")]
        if all(v is not None for v in vals[:2]):
            return tuple(float(v or 0) for v in vals)
    if isinstance(c, list) and len(c) >= 2:
        return tuple((list(map(float, c)) + [0.0])[:3])
    return (0.0, 0.0, 0.0)


def _ts(v) -> datetime | None:
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            return None
    if v > 1e15:
        return filetime(int(v))
    if v > 1e11:
        v /= 1000
    return datetime.fromtimestamp(v, tz=timezone.utc)


def parse_json(data: bytes) -> list[dict]:
    try:
        obj = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        raise ImportError_("imp.json_bad") from err
    out: list[dict] = []
    if isinstance(obj, dict) and isinstance(obj.get("spectrums"), list):
        n = int(obj.get("channelCount") or 1024)
        cal = (list(map(float, obj.get("coefficients") or [])) + [0.0, 0.0, 0.0])[:3]
        samples = []
        for s in obj["spectrums"]:
            p = [int(v) for v in (s.get("pulses") or [])][:n]
            samples.append({"t": _iso(_ts(s.get("timestamp"))), "dt": float(s.get("collectTime") or 0),
                            "counts": p + [0] * (n - len(p))})
        if not samples:
            raise ImportError_("imp.spg_empty")
        total = [sum(s["counts"][i] for s in samples) for i in range(n)]
        spg = {"type": "spectrogram", "name": obj.get("title") or "", "serial": obj.get("deviceId") or "",
               "model": obj.get("deviceModel") or "", "start": _iso(_ts(obj.get("startTimeTimestamp"))) or samples[0]["t"],
               "duration": float(sum(s["dt"] for s in samples)), "a0": cal[0], "a1": cal[1], "a2": cal[2],
               "counts": total, "samples": samples}
        if not any(cal):
            spg["needs_calibration"] = True
        return [spg]
    markers = obj.get("markers") if isinstance(obj, dict) else None
    if isinstance(markers, list):
        pts = []
        for m in markers:
            if not isinstance(m, dict) or m.get("lat") is None or m.get("lon") is None:
                continue
            t = _ts(m.get("date"))
            pts.append({"t": _iso(t), "lat": float(m["lat"]), "lon": float(m["lon"]),
                        "dose": m.get("doseRate"), "cps": m.get("countRate"),
                        "acc": m.get("accuracy", m.get("horizontalAccuracy"))})
        out.append(_track(obj.get("name") or obj.get("id") or "", obj.get("serial") or "", pts))
    spectra: list[dict] = []
    _find_spectra(obj, spectra)
    if spectra:
        rows = []
        for s in spectra:
            ch = s.get("channels") or s.get("counts") or s.get("spectrum")
            rows.append({"t": _iso(_ts(s.get("timestamp") or s.get("date") or s.get("time"))),
                         "dt": float(s.get("duration") or s.get("liveTime") or s.get("time_s") or 0),
                         "counts": [int(v) for v in ch], "cal": _cal_of(s)})
        cal = next((r["cal"] for r in rows if any(r["cal"])), (0.0, 0.0, 0.0))
        n = max(len(r["counts"]) for r in rows)
        if len(rows) == 1:
            r = rows[0]
            sp = _spectrum(obj.get("name", "") if isinstance(obj, dict) else "", r["counts"], r["dt"], cal,
                           obj.get("serial", "") if isinstance(obj, dict) else "", _ts(r["t"]) if r["t"] else None)
            out.append(sp)
        else:
            total = [sum(r["counts"][i] for r in rows if i < len(r["counts"])) for i in range(n)]
            out.append({"type": "spectrogram", "name": obj.get("name", "") if isinstance(obj, dict) else "",
                        "serial": obj.get("serial", "") if isinstance(obj, dict) else "",
                        "start": rows[0]["t"], "duration": float(sum(r["dt"] for r in rows)),
                        "a0": cal[0], "a1": cal[1], "a2": cal[2], "counts": total,
                        "samples": [{"t": r["t"], "dt": r["dt"], "counts": r["counts"]} for r in rows],
                        "notes": [T("imp.note_ios")]})
        if not any(cal):
            for o in out:
                if o["type"] != "track":
                    o["needs_calibration"] = True
    if not out:
        raise ImportError_("imp.json_empty")
    return out


def _track(name: str, serial: str, pts: list[dict]) -> dict:
    doses = sorted(float(p["dose"]) for p in pts if p.get("dose") not in (None, ""))
    unit = "µSv/h"
    if doses:
        med = doses[len(doses) // 2]
        unit = "µR/h" if med > 2.0 else "µSv/h"
    for p in pts:
        if p.get("dose") not in (None, ""):
            d = float(p["dose"])
            p["dose"] = d / 100.0 if unit == "µR/h" else d
    return {"type": "track", "name": str(name or ""), "serial": str(serial or ""), "points": pts,
            "start": pts[0]["t"] if pts else None, "duration": 0.0, "source_unit": unit}


def parse_rctrk_text(data: bytes) -> list[dict]:
    lines = data.decode("utf-8", errors="replace").splitlines()
    if not lines or not lines[0].startswith("Track:"):
        raise ImportError_("imp.no_track_file")
    head = lines[0].split("\t")
    name = head[0].replace("Track:", "").strip()
    serial = head[1].strip() if len(head) > 1 else ""
    cols = lines[1].split("\t") if len(lines) > 1 else []
    idx = {c.strip(): i for i, c in enumerate(cols)}
    pts = []
    ia = idx.get("Accuracy")
    for ln in lines[2:]:
        p = ln.split("\t")
        try:
            pts.append({"t": _iso(filetime(int(p[idx["Timestamp"]]))),
                        "lat": float(p[idx["Latitude"]]), "lon": float(p[idx["Longitude"]]),
                        "dose": float(p[idx["DoseRate"]]), "cps": float(p[idx["CountRate"]])})
        except (KeyError, ValueError, IndexError):
            continue
        try:
            pts[-1]["acc"] = float(p[ia]) if ia is not None and p[ia].strip() else None
        except (ValueError, IndexError):
            pts[-1]["acc"] = None
    if not pts:
        raise ImportError_("imp.track_empty")
    return [_track(name, serial, pts)]


def parse_gpx(data: bytes) -> list[dict]:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as err:
        raise ImportError_("imp.gpx_bad") from err
    ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
    pts = []
    for tp in root.iter(f"{ns}trkpt"):
        t = tp.findtext(f"{ns}time")
        ele = tp.findtext(f"{ns}ele")
        pts.append({"t": t, "lat": float(tp.get("lat")), "lon": float(tp.get("lon")),
                    "dose": float(ele) if ele else None, "cps": None})
    if not pts:
        raise ImportError_("imp.gpx_empty")
    name = root.findtext(f"{ns}trk/{ns}name") or ""
    tr = _track(name, "", pts)
    tr["source_unit"] = T("imp.unit_gpx")
    return [tr]


def parse_file(filename: str, data: bytes, _depth: int = 0) -> list[dict]:
    try:
        return _parse_file(filename, data, _depth)
    except ImportError_:
        raise
    except (zipfile.BadZipFile, ValueError, TypeError, KeyError, IndexError, AttributeError, UnicodeDecodeError) as err:
        raise ImportError_("imp.unreadable") from err


def _parse_file(filename: str, data: bytes, _depth: int = 0) -> list[dict]:
    if len(data) > 50 * 1024 * 1024:
        raise ImportError_("imp.too_big")
    name = (filename or "").lower()
    if name.endswith(".kmz"):
        raise ImportError_("imp.kmz")
    if data[:4] == b"PK\x03\x04":
        if _depth > 1:
            raise ImportError_("imp.nested")
        out: list[dict] = []
        budget = 200 * 1024 * 1024
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist()[:500]:
                if info.is_dir() or info.file_size > 50 * 1024 * 1024 or info.filename.startswith("__MACOSX"):
                    continue
                budget -= info.file_size
                if budget < 0:
                    raise ImportError_("imp.too_big")
                low = info.filename.lower()
                if low.endswith((".jpg", ".jpeg", ".png", ".heic")):
                    continue
                try:
                    out += parse_file(info.filename, z.read(info), _depth + 1)
                except ImportError_:
                    continue
        if not out:
            raise ImportError_("imp.zip_empty")
        return out
    head = data[:512].lstrip(b"\xef\xbb\xbf \r\n\t")
    if head.startswith(b"Spectrogram:"):
        return parse_rcspg(data)
    if head.startswith(b"Track:"):
        return parse_rctrk_text(data)
    if head[:1] in (b"{", b"["):
        return parse_json(data)
    if head.startswith(b"<"):
        if b"<gpx" in data[:2048]:
            return parse_gpx(data)
        return parse_xml(data)
    if name.endswith(".csv") or re.match(rb"^\s*\d+\s*[;,]\s*\d+", head):
        return parse_csv(data, filename)
    raise ImportError_("imp.unknown")
