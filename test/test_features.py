import gzip
from collections import deque
import io
import os
import re
import shutil
import threading
import time
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zlib
from datetime import datetime

import numpy as np

import rc
import synth
from aiohttp import FormData

from homeassistant.helpers import entity_registry as er
from hacompat import async_capture_events

DOMAIN = "radiacode_analysis"
SPEC = "sensor.radiacode_110_spectrum"
S = synth.background()
RATE = synth.background_rate()
K_BQ = 500 * 0.524 * 31.7
EFF = 0.004


def attrs(counts, duration, t):
    return {"channels": [int(x) for x in counts], "duration_s": duration, "channel_count": 1024,
            "calibration_a0": S["a0"], "calibration_a1": S["a1"], "calibration_a2": S["a2"],
            "truncated": False, "acquired_at": datetime.fromtimestamp(t).astimezone().isoformat()}


def peak(e0, cps):
    s = float(synth.AN.fwhm(e0)) / 2.355
    g = np.exp(-(synth.E - e0) ** 2 / (2 * s * s))
    return g / g.sum() * cps


def own(hass, domain, key):
    reg = er.async_get(hass)
    ids = [e.entity_id for e in reg.entities.values() if e.platform == DOMAIN and e.domain == domain
           and e.unique_id.endswith("_" + key)]
    assert ids, f"{domain} {key} fehlt"
    return hass.states.get(ids[0])


class Feed:
    def __init__(self, hass, t, seed=7):
        self.hass = hass
        self.counts = np.asarray(S["channels"], float)
        self.dur = float(S["duration_s"])
        self.t = t
        self.rng = np.random.default_rng(seed)

    async def run(self, n, step, extra=None):
        for _ in range(n):
            self.t += step
            self.dur += step
            rate = RATE + (extra if extra is not None else 0.0)
            self.counts = self.counts + self.rng.poisson(rate * step)
            rc.push_state(self.hass, str(int(self.counts.sum())), attrs(self.counts, self.dur, self.t))
            await self.hass.async_block_till_done()


async def setup(hass, options=None, t_back=0.0):
    from test_ha import setup_radiacode
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    shutil.rmtree(hass.config.path("media"), ignore_errors=True)
    hass.config.language = "de"
    await setup_radiacode(hass)
    feed = Feed(hass, time.time() - t_back)
    rc.push_state(hass, str(int(feed.counts.sum())), attrs(feed.counts, feed.dur, feed.t))
    entry = rc.entry(hass, options)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, entry.runtime_data, feed


def enc(w: str) -> str:
    return w


def pdf_text(data: bytes) -> str:
    raw = b""
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            raw += zlib.decompress(m.group(1))
        except zlib.error:
            pass
    parts = re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", raw)
    return " ".join(re.sub(rb"\\(.)", rb"\1", p).decode("cp1252") for p in parts)


async def test_activity_report_export(hass, hass_ws_client, hass_client):
    entry, mgr, feed = await setup(hass, t_back=4 * 180 + 30)
    await feed.run(4, 180)
    ws = await hass_ws_client(hass)
    client = await hass_client()

    await ws.send_json({"id": 1, "type": f"{DOMAIN}/measurement_start", "calibrate": True, "k_pct": 52.4})
    m = await ws.receive_json()
    assert not m["success"] and "Kaliumgehalt" in m["error"]["message"], m

    await ws.send_json({"id": 2, "type": f"{DOMAIN}/measurement_start", "calibrate": True, "mass_g": 500, "k_pct": 52.4,
                        "duration": 3600})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["calibrate"] == {"mass_g": 500.0, "k_pct": 52.4}, m
    assert m["result"]["name"]["de"].startswith("Kalibrierung ") and m["result"]["name"]["en"].startswith("Calibration ")
    kcl = peak(1460.8, K_BQ * 0.1066 * EFF) + synth.continuum() * 3.0
    await feed.run(20, 180, kcl)
    assert mgr.data["active_measurement"] is None
    last = mgr.data["measurements"][0]
    assert last["calibration"] is True, last
    geo = mgr.data["geometries"][0]
    print("Kalibrierung:", geo["eff_k40"], "±", geo["rel_sigma"])
    assert abs(geo["eff_k40"] / EFF - 1) < 0.05, geo
    assert geo["rel_sigma"] < 0.03

    await ws.send_json({"id": 3, "type": f"{DOMAIN}/measurement_start", "geometry_id": "000000000000", "mass_g": 400})
    m = await ws.receive_json()
    assert not m["success"] and m["error"]["message"] == "Kalibrierung nicht gefunden", m

    truth = 300.0
    eff662 = EFF * float(synth.AN.eff(661.7)) / float(synth.AN.eff(1460.8))
    cs = peak(661.7, truth * 0.4 * 0.851 * eff662) + synth.shape("Cs-137") * 0.0
    cs = cs + synth.continuum() * truth * 0.4 * 0.851 * eff662 * 1.5
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/measurement_start", "name": "Pilze", "mass_g": 400,
                        "geometry_id": geo["id"], "duration": 3600})
    m = await ws.receive_json()
    assert m["success"], m
    await feed.run(10, 180, cs)
    act = mgr.data["active_measurement"]["activity"]
    assert act and act["mass_g"] == 400.0, act
    await feed.run(10, 180, cs)
    last = mgr.data["measurements"][0]
    print("Aktivität:", last["activity"])
    assert last["activity"]["radiocesium_detected"]
    assert abs(last["activity"]["cs137"] / truth - 1) < 0.15, last["activity"]
    assert last["activity"]["limit"] == 600

    await ws.send_json({"id": 5, "type": f"{DOMAIN}/measurement_get", "measurement_id": last["id"]})
    m = await ws.receive_json()
    full = m["result"]["activity"]
    k40 = next(x for x in full["items"] if x["key"] == "K-40")
    cs137 = next(x for x in full["items"] if x["key"] == "Cs-137")
    assert not k40["detected"] and cs137["detected"] and cs137["sigma"] > 0 and cs137["mda"] < 40, full
    assert cs137["name"] == {"de": "Cäsium-137", "en": "Cesium-137"}

    await ws.send_json({"id": 6, "type": f"{DOMAIN}/measurement_activity", "measurement_id": last["id"], "mass_g": 800,
                        "geometry_id": geo["id"]})
    m = await ws.receive_json()
    assert m["success"], m
    c2 = next(x for x in m["result"]["items"] if x["key"] == "Cs-137")
    assert abs(c2["bq_kg"] * 2 / cs137["bq_kg"] - 1) < 1e-6
    assert mgr.data["measurements"][0]["activity"]["mass_g"] == 800.0

    for lang, words in (("de", ["Messprotokoll", "Radiocäsium", "Aktivität"]),
                        ("en", ["Measurement report", "Radiocesium", "Activity"])):
        r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": last["id"], "lang": lang})
        assert r.status == 200 and r.content_type == "application/pdf", r.status
        assert "attachment" in r.headers["Content-Disposition"]
        data = await r.read()
        assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
        txt = pdf_text(data)
        for w in words:
            assert enc(w) in txt, (lang, w, txt[:400])
    r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": "../../etc/passwd"})
    assert r.status in (400, 404)
    r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": "abc/def", "lang": "en"})
    assert r.status == 404 and (await r.json())["message"] == "Measurement not found"
    r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": "0123456789ab"})
    assert r.status == 404

    await ws.send_json({"id": 7, "type": f"{DOMAIN}/report_save", "measurement_id": last["id"], "lang": "en"})
    m = await ws.receive_json()
    assert m["success"] and os.path.isfile(m["result"]["path"]), m
    assert m["result"]["media_content_id"].startswith("media-source://media_source/")
    res = await hass.services.async_call(DOMAIN, "create_report", {}, blocking=True, return_response=True)
    assert os.path.isfile(res["path"]) and res["filename"].endswith(".pdf"), res

    r = await client.get(f"/api/{DOMAIN}/export", params={"source": "measurement", "ref_id": last["id"], "format": "n42"})
    assert r.status == 200, await r.text()
    root = ET.fromstring(await r.read())
    ns = {"n": "http://physics.nist.gov/N42/2011/N42"}
    meas = root.findall("n:RadMeasurement", ns)
    assert [x.find("n:MeasurementClassCode", ns).text for x in meas] == ["Foreground", "Background"]
    chans = meas[0].find("n:Spectrum/n:ChannelData", ns).text.split()
    assert len(chans) == 1023
    coef = [float(x) for x in root.find("n:EnergyCalibration/n:CoefficientValues", ns).text.split()]
    e_mid = coef[0] + coef[1] * 500 + coef[2] * 500 ** 2
    assert abs(e_mid - mgr._e_true(1023)[500]) < 1.0, (e_mid, mgr._e_true(1023)[500])

    r = await client.get(f"/api/{DOMAIN}/export", params={"source": "measurement", "ref_id": last["id"], "format": "csv"})
    assert r.status == 200
    fn = re.search(r'filename="([^"]+)"', r.headers["Content-Disposition"]).group(1)
    assert fn == "Pilze_3600s.csv", fn
    csv_bytes = await r.read()
    lines = csv_bytes.decode().splitlines()
    assert lines[:3] == ["# Pilze", "# duration_s=3600.0", "channel,counts,energy_keV"] and len(lines) == 1026, lines[:4]
    fd = FormData()
    fd.add_field("file", csv_bytes, filename=fn)
    r = await client.post(f"/api/{DOMAIN}/import", data=fd)
    body = await r.json()
    assert r.status == 200 and not body["results"][0].get("error"), body
    assert "Cäsium-137" in body["results"][0]["summary"]["de"], body

    for q in ({"source": "device", "format": "n42"}, {"source": "device", "format": "csv"},
              {"source": "background", "format": "n42"}, {"source": "import", "ref_id": body["results"][0]["id"],
                                                           "format": "csv"}):
        r = await client.get(f"/api/{DOMAIN}/export", params=q)
        assert r.status == 200, (q, await r.text())
    r = await client.get(f"/api/{DOMAIN}/export", params={"source": "x", "format": "n42"})
    assert r.status == 400
    r = await client.get(f"/api/{DOMAIN}/export", params={"source": "import", "ref_id": "zzz", "format": "n42"})
    assert r.status == 404

    await ws.send_json({"id": 8, "type": f"{DOMAIN}/spectrum_get", "source": "measurement", "ref_id": last["id"]})
    m = await ws.receive_json()
    assert m["success"] and len(m["result"]["counts"]) == len(m["result"]["energies"]) == 1023
    assert m["result"]["duration"] == 3600
    await ws.send_json({"id": 9, "type": f"{DOMAIN}/spectrum_get", "source": "background"})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["name"] == {"de": "Hintergrund", "en": "Background"}

    await hass.services.async_call(DOMAIN, "start_measurement", {"name": "Dienst", "mass": 250, "geometry": geo["name"]["de"]
                                   if isinstance(geo["name"], dict) else geo["name"]}, blocking=True)
    assert mgr.data["active_measurement"]["geometry_id"] == geo["id"]
    await hass.services.async_call(DOMAIN, "cancel_measurement", {}, blocking=True)
    res = await hass.services.async_call(DOMAIN, "start_measurement", {"calibration": True, "mass": 300}, blocking=True,
                                         return_response=True)
    assert mgr.data["active_measurement"]["calibrate"] == {"mass_g": 300.0, "k_pct": 52.4}, res
    await feed.run(4, 180)
    await hass.services.async_call(DOMAIN, "stop_measurement", {}, blocking=True)
    bad = mgr.data["measurements"][0]
    assert bad["calibration"] is False
    obj = await mgr.get_measurement(bad["id"])
    assert "K-40" in obj["calibration"]["reason"]["de"], obj["calibration"]
    assert len(mgr.data["geometries"]) == 1

    await ws.send_json({"id": 10, "type": f"{DOMAIN}/geometry_delete", "geometry_id": geo["id"]})
    m = await ws.receive_json()
    assert m["success"] and mgr.data["geometries"] == []
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_radon_rain_and_spectrogram(hass, hass_ws_client):
    hass.states.async_set("binary_sensor.regen", "off")
    entry, mgr, feed = await setup(hass, {"rain_entity": "binary_sensor.regen"}, t_back=190 * 180 + 60)
    assert mgr.rain_entity == "binary_sensor.regen"
    await feed.run(60, 180)
    r0 = own(hass, "sensor", "radon")
    print("Radon ohne Quelle:", r0.state, r0.attributes["uncertainty"], r0.attributes["window_hours"])
    assert abs(float(r0.state) - 100) < 3 * r0.attributes["uncertainty"] and r0.attributes["window_hours"] == 3.0, r0
    assert own(hass, "binary_sensor", "radon_high").state == "off"
    hass.states.async_set("binary_sensor.regen", "on")
    await hass.async_block_till_done()
    assert mgr.last_rain is not None
    extra = synth.shape("U-238-Reihe") * 3.2
    await feed.run(60, 180, extra)
    r1 = own(hass, "sensor", "radon")
    hi = own(hass, "binary_sensor", "radon_high")
    print("Radon mit Quelle:", r1.state, hi.state, hi.attributes)
    assert 240 < float(r1.state) < 360, r1
    assert hi.state == "on" and hi.attributes["after_rain"] is True and hi.attributes["since"]
    assert own(hass, "binary_sensor", "artificial").state == "off"
    hass.states.async_set("binary_sensor.regen", "off")
    await feed.run(70, 180)
    r2 = own(hass, "sensor", "radon")
    hi = own(hass, "binary_sensor", "radon_high")
    print("Radon danach:", r2.state, hi.state)
    assert float(r2.state) < 160 and hi.state == "off" and hi.attributes["after_rain"] is False

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/spectrogram", "hours": 12})
    m = await ws.receive_json()
    assert m["success"], m
    rn = [x for x in m["result"]["radon"] if x is not None]
    print("Radon-Verlauf:", len(rn), min(rn), max(rn))
    assert len(m["result"]["radon"]) == len(m["result"]["rows"])
    assert max(rn) > 200 and min(rn) < 160
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def health_rows(t_end, q, fw, seed):
    rng = np.random.default_rng(seed)
    s = float(synth.AN.fwhm(1460.8)) * fw / 2.355
    pk = np.exp(-(synth.E - 1460.8 * q) ** 2 / (2 * s * s))
    rate = synth.continuum() * 14.0 + pk / pk.sum() * 0.6
    return [(t_end - 1800 * (11 - i), 1800.0, rng.poisson(rate * 1800).astype(float), True, None) for i in range(12)]


async def test_detector_health(hass):
    entry, mgr, feed = await setup(hass)
    g = mgr._cal()[0]
    assert g and abs(g - synth.GAIN) < 0.01
    st = own(hass, "sensor", "detector")
    assert st.state == "unknown", st
    now = time.time()
    coef = 0.05
    for k in range(12):
        t_end = now - (11 - k) * 6 * 3600
        temp = 15.0 + 1.5 * k
        q = synth.GAIN / g * (1 + coef * (temp - 20.0) / 100)
        mgr.rows = deque(health_rows(t_end, q, 1.0, k))
        mgr.temps.append((t_end - 3600, temp))
        await mgr._update_health(t_end)
    h = mgr.health_summary()
    print("Zustand:", {k: v for k, v in h.items() if k != "points"})
    assert h["status"] == "ok" and len(h["points"]) == 12
    assert abs(h["resolution"] / h["reference"] - 1) < 0.08 and h["reference_kind"] == "model", h
    assert abs(h["temp_coef"] + coef) < 0.012, h
    assert abs(h["drift"] + coef * (31.5 - 20.0)) < 0.25, h
    mgr._notify()
    await hass.async_block_till_done()
    st = own(hass, "sensor", "detector")
    assert st.state == "ok" and st.attributes["temperature_coefficient_pct_per_k"] == h["temp_coef"], st

    mgr.data["health"] = []
    mgr.temps.clear()
    for k in range(6):
        t_end = now - (5 - k) * 3600
        mgr.rows = deque(health_rows(t_end, synth.GAIN / g, 1.5, 100 + k))
        await mgr._update_health(t_end)
    h = mgr.health_summary()
    print("Verschlechtert:", h["status"], h["resolution"], h["reference"])
    assert h["status"] == "resolution" and h["temp_coef"] is None
    mgr.data["health"] = []
    for k in range(6):
        t_end = now - (5 - k) * 3600
        mgr.rows = deque(health_rows(t_end, synth.GAIN / g * 1.03, 1.0, 200 + k))
        await mgr._update_health(t_end)
    h = mgr.health_summary()
    print("Verschoben:", h["status"], h["drift"])
    assert h["status"] == "drift" and h["drift"] < -2.5
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_folder_import_and_options(hass, tmp_path):
    folder = tmp_path / "radiacode"
    loop_thread, on_loop = threading.get_ident(), []
    orig = type(hass.config).is_allowed_path

    def spy(self, path):
        on_loop.append(threading.get_ident() == loop_thread)
        return orig(self, path)
    patcher = patch.object(type(hass.config), "is_allowed_path", spy)
    patcher.start()
    entry, mgr, feed = await setup(hass)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] == "form"
    base = {"live_window_min": 30, "analysis_interval_min": 10, "retention_days": 90, "poll_interval": 5,
            "spectrum_interval": 60, "acknowledged_writes": False}
    r = await hass.config_entries.options.async_configure(r["flow_id"], {**base, "import_folder": "/etc"})
    assert r["type"] == "form" and r["errors"] == {"import_folder": "folder_not_allowed"}, r
    hass.config.allowlist_external_dirs.add(str(tmp_path))
    r = await hass.config_entries.options.async_configure(r["flow_id"], {**base, "import_folder": str(folder) + "/",
                                                                          "rain_entity": "sensor.regenmenge"})
    assert r["type"] == "create_entry", r
    assert entry.options["import_folder"] == str(folder) and entry.options["rain_entity"] == "sensor.regenmenge"
    await hass.async_block_till_done()
    mgr = entry.runtime_data
    assert mgr.import_folder == str(folder) and folder.is_dir()
    events = async_capture_events(hass, f"{DOMAIN}_import_finished")
    c = synth.counts(synth.background_rate() + synth.sample_rate("Cs-137", 40.0), 600, 5)
    (folder / "Probe1.xml").write_bytes(synth.radiacode_xml("Probe1", c, 600))
    (folder / "kaputt.xml").write_bytes(b"<xml>nix</xml>")
    (folder / "notiz.txt").write_bytes(b"egal")
    (folder / "frisch.xml").write_bytes(synth.radiacode_xml("frisch", c, 600))
    old = time.time() - 120
    for fn in ("Probe1.xml", "kaputt.xml", "notiz.txt"):
        os.utime(folder / fn, (old, old))
    await mgr._scan_folder()
    await hass.async_block_till_done()
    names = sorted(e.data["name"] for e in events)
    print("Ereignisse:", [(e.data["name"], e.data["error"] if "error" in e.data else e.data["summary"]) for e in events])
    assert names == ["Probe1.xml", "kaputt.xml"], names
    ok = next(e for e in events if e.data["name"] == "Probe1.xml")
    assert ok.data["auto"] is True and "Cäsium-137" in ok.data["summary"]
    bad = next(e for e in events if e.data["name"] == "kaputt.xml")
    assert bad.data["error"] and bad.data["id"] is None
    assert mgr.data["imports"][0]["auto"] is True and mgr.scan["count"] == 1
    os.utime(folder / "frisch.xml", (old, old))
    await mgr._scan_folder()
    await mgr._scan_folder()
    await hass.async_block_till_done()
    assert sorted(e.data["name"] for e in events) == ["Probe1.xml", "frisch.xml", "kaputt.xml"]
    st = mgr.state()
    assert st["import_folder"]["path"] == str(folder) and st["import_folder"]["count"] == 2 and not st["import_folder"]["error"]

    hass.config.allowlist_external_dirs.discard(str(tmp_path))
    await mgr._scan_folder()
    assert "nicht freigegeben" in mgr.scan["error"]["de"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    patcher.stop()
    assert on_loop and not any(on_loop), on_loop


async def test_report_texts(hass):
    from custom_components.radiacode_analysis import report
    from custom_components.radiacode_analysis.i18n import T
    act = {"mass_g": 400.0, "geometry": "Becher 500 ml", "geometry_id": "abc", "radiocesium": 312.4,
           "radiocesium_sigma": 51.0, "radiocesium_detected": True, "radiocesium_mda": 12.0,
           "limits": {"general": 600, "milk_infant": 370},
           "items": [{"key": "Cs-137", "name": {"de": "Cäsium-137", "en": "Cesium-137"}, "line": 661.7, "bq_kg": 312.4,
                      "sigma": 51.0, "mda": 12.0, "detected": True},
                     {"key": "K-40", "name": {"de": "Kalium-40", "en": "Potassium-40"}, "line": 1460.8, "bq_kg": 3.0,
                      "sigma": 20.0, "mda": 60.0, "detected": False}]}
    ctx = {"name": "Maronen", "device": "RC-110 · RC-110-000000", "started": "2026-12-26T10:00:00+01:00",
           "ended": "2026-12-26T11:00:00+01:00", "elapsed": 3600, "status": T("state.finished"),
           "background": T("rep.bg_auto", h={"de": "12,5", "en": "12.5"}),
           "result": {"ok": True, "summary": {"de": "Cäsium-137", "en": "Cesium-137"},
                      "nuclides": [{"key": "Cs-137", "name": "Cäsium-137", "name_en": "Cesium-137", "group": "künstlich",
                                    "level": "sicher", "fit_sigma": 25.3, "lines_found": [661.7]}],
                      "notes": [T("note.shielded", x=12.0)]},
           "activity": act, "calibration": None, "error": None, "energies": [float(x) for x in np.linspace(20, 3000, 300)],
           "sample": [50] * 300, "expected": [40.0] * 300, "version": "1.3.0", "created": "2026-12-26T11:05:00+01:00"}
    for lang, words in (("de", ["Messprotokoll", "Maronen", "Radiocäsium (Cs-134 + Cs-137): 312,4 ± 51,0 Bq/kg",
                                "unter dem Höchstwert von 600", "Cäsium-137", "Seite 1 von 1", "künstlich", "sicher",
                                "Durchführungsverordnung (EU) 2020/1158"]),
                        ("en", ["Measurement report", "Radiocesium (Cs-134 + Cs-137): 312.4 ± 51.0 Bq/kg",
                                "below the maximum level of 600", "Cesium-137", "Page 1 of 1", "artificial", "certain",
                                "< 60.0 (not detected)", "Implementing Regulation (EU) 2020/1158"])):
        data = report.build_report(ctx, lang)
        assert data.startswith(b"%PDF-1.4")
        txt = pdf_text(data)
        for w in words:
            assert enc(w) in txt, (lang, w, txt)
    act["radiocesium"] = 812.0
    txt = pdf_text(report.build_report(ctx, "de"))
    assert enc("über dem Höchstwert von 600") in txt
    ctx["activity"] = None
    ctx["calibration"] = {"ok": True, "eff_k40": 0.0042, "rel_sigma": 0.02, "activity_bq": 8305.4}
    txt = pdf_text(report.build_report(ctx, "en"))
    assert enc("0.420 % (± 0.008 %)") in txt and enc("8,305 Bq") in txt, txt[-1500:]
    assert gzip is not None and io is not None


async def test_database_commands_run_off_the_event_loop(hass, hass_ws_client):
    from custom_components.radiacode_analysis.nucdb import NuclideDB
    entry, mgr, feed = await setup(hass)
    loop_thread, calls = threading.get_ident(), []

    def spy(name):
        orig = getattr(NuclideDB, name)

        def inner(self, *a, **k):
            calls.append((name, threading.get_ident() == loop_thread))
            return orig(self, *a, **k)
        return patch.object(NuclideDB, name, inner)
    patchers = [spy(n) for n in ("lookup", "search", "detail", "wiki_list")]
    for p in patchers:
        p.start()
    try:
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": f"{DOMAIN}/lookup", "energy": 662})
        m = await ws.receive_json()
        assert m["success"] and m["result"]["lines"], m
        top = m["result"]["lines"][0]
        assert top["library_key"] and abs(top["energy"] - 661.66) < 3, top
        await ws.send_json({"id": 2, "type": f"{DOMAIN}/nuclide_search", "query": "Cs-137"})
        m = await ws.receive_json()
        assert m["success"] and m["result"][0]["symbol"] == "Cs137", m
        await ws.send_json({"id": 3, "type": f"{DOMAIN}/nuclide_search", "query": "1460,8"})
        m = await ws.receive_json()
        assert m["success"] and any(x["symbol"] == "K40" for x in m["result"]), m
        await ws.send_json({"id": 4, "type": f"{DOMAIN}/nuclide_search", "query": "U"})
        m = await ws.receive_json()
        assert m["success"] and 0 < len(m["result"]) <= 100, m
        await ws.send_json({"id": 5, "type": f"{DOMAIN}/nuclide_detail", "symbol": "Cs137"})
        m = await ws.receive_json()
        assert m["success"] and m["result"]["wiki"]["cat"] == "fallout", m
        await ws.send_json({"id": 6, "type": f"{DOMAIN}/nuclide_detail", "symbol": "Xx999"})
        m = await ws.receive_json()
        assert not m["success"] and m["error"]["code"] == "failed", m
        await ws.send_json({"id": 7, "type": f"{DOMAIN}/wiki_list"})
        m = await ws.receive_json()
        assert m["success"] and len(m["result"]) == 91, m
        await ws.send_json({"id": 8, "type": f"{DOMAIN}/lookup", "energy": "abc"})
        m = await ws.receive_json()
        assert not m["success"], m
    finally:
        for p in patchers:
            p.stop()
    print("Aufrufe:", calls)
    assert {n for n, _ in calls} == {"lookup", "search", "detail", "wiki_list"}
    assert not any(on for _, on in calls), calls
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
