import math
import re
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pytest
import rc
import synth
from aiohttp import FormData
from test_features import EFF, K_BQ, own, pdf_text, peak, setup

from custom_components.radiacode_analysis import bfs, quant, report, stats, tracks

DOMAIN = "radiacode_analysis"
TZ = ZoneInfo("Europe/Berlin")
OPTS = {"live_window_min": 30, "analysis_interval_min": 10, "retention_days": 90, "poll_interval": 5,
        "spectrum_interval": 60, "acknowledged_writes": False}


def raw(lines):
    m = np.zeros_like(synth.E)
    for e, i in lines.items():
        if e < 40 or i < 1e-4:
            continue
        s = float(synth.AN.fwhm(e)) / 2.355
        w = i * synth.AN.eff(e)
        m += w * np.exp(-(synth.E - e) ** 2 / (2 * s * s)) * synth.DE / (s * 2.5066)
        k = 2 * e / 511.0
        ec, eb = e * k / (1 + k), e / (1 + k)
        if e > 100:
            sc = float(synth.AN.fwhm(ec)) / 2.355
            m += w * 0.8 * (e / 300.0) ** 0.8 * 0.5 * (1 - synth._ERF((synth.E - ec) / (sc * 1.414))) / ec * synth.DE
            sb = 1.5 * float(synth.AN.fwhm(eb)) / 2.355
            m += w * 0.04 * np.exp(-(synth.E - eb) ** 2 / (2 * sb * sb)) * synth.DE / (sb * 2.5066)
    return m


def material_rate(acts: dict, kg: float, eff: float) -> np.ndarray:
    lines = {"Ra-226": synth.DB.chain_lines("Ra226"), "Th-232": synth.DB.library_lines("Th-232-Reihe"),
             "K-40": {1460.8: 0.1066}}
    out = np.zeros_like(synth.E)
    for k, a in acts.items():
        out += a * kg * eff / float(synth.AN.eff(1460.8)) * raw(lines[k])
    return out


def test_intake_dose_matches_bfs_example():
    res = quant.intake_dose([{"key": "Cs-137", "bq_kg": 2000.0, "sigma": 100.0, "mda": 5.0, "detected": True},
                             {"key": "K-40", "bq_kg": 100.0, "sigma": 10.0, "mda": 5.0, "detected": True}], 200)
    assert res["kg_year"] == 10.4
    assert abs(res["usv"] - 270.4) < 0.01, res
    assert abs(res["sigma"] - 13.52) < 0.01
    assert [x["key"] for x in res["items"]] == ["Cs-137"]
    nd = quant.intake_dose([{"key": "Cs-137", "bq_kg": 1.0, "sigma": 3.0, "mda": 8.0, "detected": False}], 100)
    assert not nd["detected"] and nd["usv"] == 0 and abs(nd["items"][0]["below"] - 8 * 5.2 * 0.013) < 1e-3
    assert quant.intake_dose([], 0) is None


def test_material_index_on_synthetic_spectra():
    eff, kg, t = 0.004, 1.0, 6 * 3600
    truth = {"Ra-226": 120.0, "Th-232": 80.0, "K-40": 1000.0}
    sig = material_rate(truth, kg, eff)
    bgr = synth.background_rate()
    vals = []
    for seed in range(6):
        rng = np.random.default_rng(seed)
        smp = rng.poisson((sig + bgr) * t).astype(float)
        bg = rng.poisson(bgr * 30 * 86400).astype(float)
        k = t / (30 * 86400)
        m = quant.material(smp - bg * k, np.maximum(smp, 1) + np.maximum(bg, 1) * k * k, synth.E, synth.AN.fwhm,
                           synth.AN.eff, t, 1000, {"eff_k40": eff, "rel_sigma": 0.02}, quant.material_lines(synth.DB),
                           "bulk")
        vals.append(m)
    for key, tr in truth.items():
        mean = np.mean([next(i["bq_kg"] for i in m["items"] if i["key"] == key) for m in vals])
        assert abs(mean / tr - 1) < 0.05, (key, mean)
    idx = np.mean([m["index"] for m in vals])
    assert abs(idx / (120 / 300 + 80 / 200 + 1000 / 3000) - 1) < 0.05, idx
    m = vals[0]
    assert m["level"] == "high" and m["limits"] == [0.5, 1.0] and not m["upper_bound"]
    m2 = quant.material(np.zeros(1024), np.ones(1024), synth.E, synth.AN.fwhm, synth.AN.eff, t, 1000,
                        {"eff_k40": eff}, quant.material_lines(synth.DB), "surface")
    assert m2["upper_bound"] and m2["limits"] == [2.0, 6.0] and m2["level"] == "low"
    assert all(not i["detected"] for i in m2["items"])


def test_decay_forecast():
    hl = {"I-131": 8.0 * 86400, "Tc-99m": 6.0 * 3600, "Cs-137": 30 * 365.25 * 86400, "K-40": 1e17}
    nucs = [{"key": "I-131", "group": "medizinisch", "fit_sigma": 20.0},
            {"key": "Tc-99m", "group": "medizinisch", "fit_sigma": 4.0},
            {"key": "Cs-137", "group": "künstlich", "fit_sigma": 50.0},
            {"key": "K-40", "group": "natürlich", "fit_sigma": 30.0}]
    out = quant.decay_forecast(nucs, hl.get, 1000.0)
    assert [x["key"] for x in out] == ["I-131", "Tc-99m"]
    assert abs(out[0]["seconds"] - 8 * 86400 * 2) < 2 and out[0]["until"] == 1000.0 + out[0]["seconds"]
    assert out[1]["seconds"] == 0


def test_dose_tracker_statistics():
    store = {}
    d = stats.DoseTracker(store, TZ)
    t0 = datetime(2026, 12, 1, 0, 0, tzinfo=TZ).timestamp()
    assert d.summary(t0)["day"]["dose"] is None
    t = t0
    assert not d.add(t, 0.1, True)
    while t < t0 + 3 * 86400:
        t += 10
        hour = int((t - t0) // 3600)
        rate = 0.2 if hour == 50 else 0.1
        d.add(t, rate, True)
    now = t
    s = d.summary(now)
    assert abs(s["baseline"] - 0.1) < 1e-9
    assert abs(s["month"]["dose"] - (3 * 24 * 0.1 + 0.1)) < 0.01, s["month"]
    assert abs(d._excess(store["days"][2], s["baseline"]) - 0.1) < 0.001, store["days"]
    assert abs(s["month"]["excess"] - 0.1) < 0.002, s["month"]
    assert s["estimate"]["msv_year"] is not None and abs(s["estimate"]["msv_year"] - 0.1014 * 8.76) < 0.01
    assert len(store["days"]) == 4 and abs(store["days"][0][3] - 0.1) < 1e-9 and store["days"][3][3] is None
    assert not d.add(now + 500, 0.1, True)
    assert not d.add(now + 505, 0.1, False)
    assert d.add(now + 510, 0.1, True)
    assert not d.add(now + 400, 0.1, True)
    later = datetime(2027, 1, 1, 12, tzinfo=TZ).timestamp()
    s2 = d.summary(later)
    assert s2["year"]["dose"] == 0.0 and s2["month"]["days"] == 0 and s2["day"]["dose"] == 0.0


def test_radon_tracker_averages_profile_and_rain():
    r = stats.RadonTracker({}, TZ)
    t0 = datetime(2026, 11, 1, 0, 0, tzinfo=TZ).timestamp()
    for i in range(35 * 24):
        h = t0 + i * 3600
        hour = datetime.fromtimestamp(h, TZ).hour
        rain = i % 24 in (10, 11, 12, 13, 14, 15, 16, 17) and (i // 24) % 3 == 0
        rate = 1.0 * (1.3 if hour < 6 else 1.0) * (1.5 if rain else 1.0)
        r.add(h, rate, 0.05, 3600, rain, False)
    now = t0 + 35 * 24 * 3600
    av = r.averages(now, 1.0)
    assert set(av) == {"24h", "7d", "30d", "1y"}
    assert av["7d"]["hours"] == 168 and av["24h"]["hours"] == 24
    assert 100 < av["30d"]["index"] < 125
    assert av["1y"]["hours"] >= 35 * 24 - 24
    prof = r.profile(now, 1.0)
    assert prof["peak_hour"] < 6 and prof["low_hour"] >= 6 and len(prof["values"]) == 24
    eff = r.rain_effect(now)
    assert 35 < eff < 65, eff
    assert r.averages(now, None)["7d"] is None and r.profile(now, 0) is None
    r.add(t0, 5.0, 0.1, 3600, False, False)
    assert len(r.d["hours"]) == 31 * 24


def test_bfs_helpers():
    feats = [{"properties": {"kenn": "031020004", "name": "A", "site_status": 1, "value": 0.1, "end_measure": "2026-12-26T21:00:00Z"},
              "geometry": {"coordinates": [10.33, 52.15]}},
             {"properties": {"kenn": "031020005", "name": "B", "site_status": 2, "value": 0.1},
              "geometry": {"coordinates": [10.0, 52.0]}},
             {"properties": {"kenn": "031020006", "name": "C", "site_status": 1, "value": 0.09},
              "geometry": {"coordinates": [11.0, 53.0]}}]
    st = bfs.nearest(feats, 52.01, 10.01)
    assert st["kenn"] == "031020004" and 15 < st["distance_km"] < 30, st
    assert abs(bfs.distance_km(52.0, 10.0, 52.0, 11.0) - 68.4) < 0.5
    assert bfs.compare(0.12, 0.1, 0.1, 0.1)["state"] == "local"
    assert bfs.compare(0.12, 0.1, 0.13, 0.1)["state"] == "regional"
    assert bfs.compare(0.1, 0.1, 0.13, 0.1)["state"] == "station"
    assert bfs.compare(0.105, 0.1, 0.1, 0.1)["state"] == "normal"
    assert bfs.compare(None, 0.1, 0.1, 0.1)["state"] is None
    ser = bfs.parse_series({"features": [{"properties": {"end_measure": "2026-12-26T21:00:00Z", "value": 0.1}},
                                         {"properties": {"end_measure": "2026-12-26T20:00:00Z", "value": 0.2}},
                                         {"properties": {"end_measure": "x", "value": 0.2}}]})
    assert [v for _t, v in ser] == [0.2, 0.1]
    assert bfs.median([3, 1, 2, 4]) == 2.5 and bfs.median([]) is None
    assert not bfs.KENN.match("12345678") and bfs.KENN.match("031020004")


def test_track_cleaning_lag_and_hotspots():
    rng = np.random.default_rng(1)
    hot = (50.0005, 8.0)
    pts, t, x, direction, passes, rates = [], 1766750000.0, 0.0, 1, 4, []
    while passes:
        lat = 50.0 + (x - 200) / tracks.M_LAT
        d = float(tracks.distance(lat, 8.0, hot[0], hot[1]))
        rates.append((t, lat, 8.0 * (1 + 30 * math.exp(-(d / 6.0) ** 2))))
        x += direction * 1.4
        if x > 400 or x < 0:
            direction, passes = -direction, passes - 1
        t += 1.0
    sm, a = 0.0, 1 - math.exp(-1 / 5.0)
    for i, (tt, lat, r) in enumerate(rates):
        sm = r if i == 0 else sm + a * (r - sm)
        v = rng.poisson(sm * 3) / 3
        pts.append({"t": tt, "lat": lat, "lon": 8.0, "dose": round(v * 0.0125, 4), "cps": round(v, 2), "acc": 5.0})
    for i in range(100, 108):
        pts[i]["dose"], pts[i]["cps"] = pts[99]["dose"], pts[99]["cps"]
    pts[200]["lat"] += 0.01
    pts[300]["acc"] = 120.0
    pts.append({"t": "kaputt", "lat": 1, "lon": 2})
    b = tracks.build(pts, TZ)
    s = b["summary"]
    assert s["removed"] == {"gps": 2, "stuck": 8, "empty": 0}, s["removed"]
    assert s["lag_found"] and 2 <= s["lag_s"] <= 6, s["lag_s"]
    assert len(s["hotspots"]) == 1
    h = s["hotspots"][0]
    assert float(tracks.distance(h["lat"], h["lon"], hot[0], hot[1])) < 10 and h["ratio"] > 5
    assert 1.5 < s["km"] < 1.7 and s["day"] == datetime.fromtimestamp(1766750000, TZ).strftime("%Y-%m-%d") and not s["flight"]
    assert abs(sum(s["classes"]) - (s["end"] - s["start"])) < 60
    g = tracks.grid([(b["points"], s["lag_s"])], 1)
    assert g["size_m"] == 60 and g["hotspots"] and g["background"] > 0
    flat = tracks.build([{"t": 1766750000 + i, "lat": 50 + i * 1e-5, "lon": 8.0, "dose": 0.1 + (i % 7) * 0.001, "cps": 8 + i % 5}
                         for i in range(300)], TZ)
    assert not flat["summary"]["lag_found"] and flat["summary"]["lag_s"] == 0 and flat["summary"]["hotspots"] == []
    gpx = tracks.build([{"t": 1766750000 + i, "lat": 50 + i * 1e-5, "lon": 8.0, "dose": 0.1, "cps": None} for i in range(50)], TZ)
    assert gpx["summary"]["removed"]["stuck"] == 0 and gpx["summary"]["points"] == 50
    assert tracks.build([{"t": 1, "lat": 0, "lon": 0, "dose": 0.1}], TZ) is None
    fl = tracks.build([{"t": 1766750000 + i * 10, "lat": 50 + i * 0.02, "lon": 8.0, "dose": 1.5, "cps": 100 + i % 3}
                       for i in range(100)], TZ)
    assert fl["summary"]["flight"] and fl["summary"]["removed"]["gps"] == 0


async def test_dose_statistics_from_device(hass):
    entry, mgr, feed = await setup(hass)
    c = rc.coordinator(hass)
    base = c.data
    clock = [math.floor(time.time() / 3600) * 3600 + 600]
    with patch("custom_components.radiacode_analysis.manager.time.time", side_effect=lambda: clock[0]):
        for i in range(13):
            clock[0] += 5.0
            sensors = replace(base.sensors, dose_rate=0.36, measurement_time=datetime.fromtimestamp(clock[0], UTC))
            c.async_set_updated_data(replace(base, sensors=sensors))
            await hass.async_block_till_done()
        sensors = replace(base.sensors, dose_rate=0.36, measurement_time=datetime.fromtimestamp(clock[0], UTC))
        c.async_set_updated_data(replace(base, sensors=sensors))
        await hass.async_block_till_done()
    expected = 0.36 * 60 / 3600
    assert abs(mgr.dose.d["hours"][-1][1] - expected) < 1e-9, mgr.dose.d["hours"]
    mgr._notify()
    await hass.async_block_till_done()
    st = own(hass, "sensor", "dose_today")
    assert abs(float(st.state) - expected) < 1e-3, st
    assert st.attributes["unit_of_measurement"] == "µSv" and st.attributes["state_class"] == "total"
    assert "last_reset" in st.attributes
    assert own(hass, "sensor", "dose_today_excess").state == "unknown"
    assert own(hass, "sensor", "dose_annual").state == "unknown"
    assert own(hass, "sensor", "radon_7d").state == "unknown"
    mgr.data["active_measurement"] = {"id": "x"}
    n = mgr.dose.d["hours"][-1][1]
    with patch("custom_components.radiacode_analysis.manager.time.time", return_value=clock[0] + 5):
        c.async_set_updated_data(replace(base, sensors=replace(base.sensors, dose_rate=1.0,
                                                               measurement_time=datetime.fromtimestamp(clock[0] + 5, UTC))))
        await hass.async_block_till_done()
    assert mgr.dose.d["hours"][-1][1] == n
    mgr.data["active_measurement"] = None
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    mgr2 = entry.runtime_data
    assert abs(mgr2.dose.d["hours"][-1][1] - n) < 1e-12
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_radon_hourly_statistics(hass):
    entry, mgr, feed = await setup(hass, t_back=9 * 3600)
    await feed.run(54, 600)
    hours = mgr.rn_stats.d["hours"]
    assert len(hours) >= 4, hours
    assert all(h[3] >= 1800 for h in hours)
    summ = mgr.radon_summary()
    assert summ["averages"]["24h"] is not None and 70 < summ["averages"]["24h"]["index"] < 130, summ
    mgr._notify()
    await hass.async_block_till_done()
    st = own(hass, "sensor", "radon_24h")
    assert st.state not in ("unknown", "unavailable") and st.attributes["basis_hours"] >= 6
    attrs_ = own(hass, "sensor", "radon").attributes
    assert "daily_profile" in attrs_ and "rain_effect_pct" in attrs_
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_sample_kinds_material_and_intake(hass, hass_ws_client, hass_client):
    entry, mgr, feed = await setup(hass, t_back=4 * 180 + 30)
    await feed.run(4, 180)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/measurement_start", "calibrate": True, "mass_g": 500, "k_pct": 52.4,
                        "duration": 3600})
    assert (await ws.receive_json())["success"]
    await feed.run(20, 180, peak(1460.8, K_BQ * 0.1066 * EFF) + synth.continuum() * 3.0)
    geo = mgr.data["geometries"][0]

    truth = {"Ra-226": 150.0, "Th-232": 100.0, "K-40": 900.0}
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/measurement_start", "name": "Granit", "mass_g": 500,
                        "geometry_id": geo["id"], "duration": 4 * 3600, "kind": "material", "usage": "surface"})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["kind"] == "material" and m["result"]["usage"] == "surface", m
    await feed.run(24, 600, material_rate(truth, 0.5, geo["eff_k40"]))
    last = mgr.data["measurements"][0]
    assert last["activity"]["kind"] == "material" and last["activity"]["usage"] == "surface", last["activity"]
    obj = await mgr.get_measurement(last["id"])
    mat = obj["activity"]["material"]
    for it in mat["items"]:
        assert it["detected"] and abs(it["bq_kg"] / truth[it["key"]] - 1) < 0.2, it
        assert it["name"]["de"] and it["name"]["en"]
    idx_true = 150 / 300 + 100 / 200 + 900 / 3000
    assert abs(mat["index"] / idx_true - 1) < 0.2 and mat["level"] == "low", mat
    for lang, words in (("de", ["Baustoff-Bewertung", "Aktivitätskonzentrationsindex", "Oberfläche"]),
                        ("en", ["Building material assessment", "Activity concentration index", "surface"])):
        r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": last["id"], "lang": lang})
        txt = pdf_text(await r.read())
        for w in words:
            assert w in txt, (lang, w)

    await ws.send_json({"id": 3, "type": f"{DOMAIN}/measurement_activity", "measurement_id": last["id"], "mass_g": 500,
                        "geometry_id": geo["id"], "kind": "material", "usage": "bulk"})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["material"]["level"] == "high" and m["result"]["material"]["limits"] == [0.5, 1.0]

    eff662 = geo["eff_k40"] * float(synth.AN.eff(661.7)) / float(synth.AN.eff(1460.8))
    cs = peak(661.7, 400 * 0.4 * 0.851 * eff662) + synth.continuum() * 400 * 0.4 * 0.851 * eff662 * 1.5
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/measurement_start", "name": "Pilze", "mass_g": 400,
                        "geometry_id": geo["id"], "duration": 3600, "kind": "food", "intake_g_week": 200})
    assert (await ws.receive_json())["success"]
    await feed.run(20, 180, cs)
    last = mgr.data["measurements"][0]
    obj = await mgr.get_measurement(last["id"])
    intake = obj["activity"]["intake"]
    cs137 = next(x for x in obj["activity"]["items"] if x["key"] == "Cs-137")
    assert intake["detected"] and abs(intake["usv"] - cs137["bq_kg"] * 10.4 * 0.013) < 0.01, intake
    assert last["activity"]["intake_usv"] == intake["usv"]
    r = await client.get(f"/api/{DOMAIN}/report", params={"measurement_id": last["id"], "lang": "de"})
    assert "Verzehrdosis" in pdf_text(await r.read())
    await ws.send_json({"id": 5, "type": f"{DOMAIN}/measurement_activity", "measurement_id": last["id"], "mass_g": 400,
                        "geometry_id": geo["id"], "kind": "other"})
    m = await ws.receive_json()
    assert m["success"] and "intake" not in m["result"] and "material" not in m["result"]
    await ws.send_json({"id": 6, "type": f"{DOMAIN}/measurement_start", "kind": "wood"})
    assert not (await ws.receive_json())["success"]
    await hass.services.async_call(DOMAIN, "start_measurement", {"name": "Dienst", "mass": 250, "geometry": geo["id"],
                                                                 "kind": "food", "intake": 150}, blocking=True)
    assert mgr.data["active_measurement"]["intake_g_week"] == 150.0
    await hass.services.async_call(DOMAIN, "cancel_measurement", {}, blocking=True)
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_decay_in_live_result(hass):
    entry, mgr, feed = await setup(hass, t_back=12 * 180)
    await feed.run(4, 180)
    i131 = peak(364.5, 3.0) + peak(637.0, 0.25) + synth.continuum() * 2.0
    await feed.run(8, 180, i131)
    live = mgr.live
    assert any(n["key"] == "I-131" for n in live.get("nuclides", [])), live.get("summary")
    dec = next(x for x in live["decay"] if x["key"] == "I-131")
    assert dec["half_life_s"] == synth.DB.half_life("I131") and dec["seconds"] > 0
    assert dec["name"]["de"].startswith("Iod") or dec["name"]["de"].startswith("I")
    mgr._notify()
    await hass.async_block_till_done()
    att = own(hass, "sensor", "live").attributes["decay"]
    assert att and att[0]["nuclide"] and att[0]["half_life_h"] > 100
    art = own(hass, "binary_sensor", "artificial")
    if art.state == "on":
        assert art.attributes["decay"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_bfs_comparison(hass):
    hass.config.latitude, hass.config.longitude = 52.16, 10.35
    calls = []
    series = {"features": [{"properties": {"end_measure": datetime.fromtimestamp(time.time() - 3600 * i, UTC)
                                           .strftime("%Y-%m-%dT%H:00:00Z"), "value": 0.098 if i else 0.125}}
                           for i in range(1, 100)] + [{"properties": {"end_measure": datetime.fromtimestamp(
                               time.time(), UTC).strftime("%Y-%m-%dT%H:00:00Z"), "value": 0.125}}]}
    now_txt = datetime.fromtimestamp(time.time(), UTC).strftime("%Y-%m-%dT%H:00:00Z")
    station = {"properties": {"kenn": "031020004", "name": "Salzgitter-Lebenstedt", "site_status": 1, "value": 0.125,
                              "value_cosmic": 0.043, "value_terrestrial": 0.082, "end_measure": now_txt,
                              "height_above_sea": 98, "validated": 1}, "geometry": {"coordinates": [10.33, 52.15]}}
    other = {"properties": {"kenn": "011110001", "name": "Weit weg", "site_status": 1, "value": 0.08},
             "geometry": {"coordinates": [8.0, 54.0]}}

    async def fake_get(session, params):
        calls.append(params)
        if params["typeName"] == bfs.SERIES:
            assert params["viewparams"] == "kenn:031020004" and params["sortBy"] == "end_measure D"
            return series
        if "CQL_FILTER" in params:
            return {"features": [station] if "031020004" in params["CQL_FILTER"] else []}
        return {"features": [other, station]}

    with patch.object(bfs, "_get", fake_get):
        entry, mgr, feed = await setup(hass, options={"bfs_compare": True})
        await hass.async_block_till_done()
        assert mgr.data["bfs_auto"]["kenn"] == "031020004"
        assert not any("CQL_FILTER" in c for c in calls)
        now = time.time()
        h0 = stats.hour_start(now, mgr.dose.tz)
        mgr.dose.d["hours"] = [[h0 - 3600 * k, 0.1, 3600, 0] for k in range(30, 1, -1)] + [[h0 - 3600, 0.13, 3600, 0]]
        mgr._notify()
        await hass.async_block_till_done()
        st = own(hass, "sensor", "bfs_dose_rate")
        assert float(st.state) == 0.125 and st.attributes["station"] == "Salzgitter-Lebenstedt"
        assert st.attributes["attribution"].startswith("Bundesamt für Strahlenschutz")
        assert 0 < st.attributes["distance_km"] < 3
        cmpst = own(hass, "sensor", "bfs_comparison")
        assert cmpst.state == "regional", cmpst.attributes
        calls.clear()
        await mgr._bfs_update()
        assert any("CQL_FILTER" in c for c in calls) and not any(c["typeName"] == bfs.LATEST and "CQL_FILTER" not in c
                                                                for c in calls)
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    async def broken(session, params):
        raise bfs.BfsError("HTTP 503")

    with patch.object(bfs, "_get", broken):
        entry2 = rc.entry(hass, {"bfs_compare": True, "bfs_station": "031020004"}, address="AA:BB:CC:DD:EE:02",
                          name="Radiacode 103", serial="RC-103-000001", title="Radiacode Analyse – Radiacode 103")
        assert await hass.config_entries.async_setup(entry2.entry_id)
        await hass.async_block_till_done()
        assert entry2.runtime_data.bfs["error"] == {"de": "HTTP 503", "en": "HTTP 503"}
        assert entry2.runtime_data.bfs_summary()["error"]["en"] == "HTTP 503"
        assert hass.states.get("sensor.radiacode_103_dosisleistung_bfs_messstelle").attributes["error"] == "HTTP 503"
        await hass.config_entries.async_unload(entry2.entry_id)
        await hass.async_block_till_done()

    hass.config_entries.async_update_entry(entry, options={**OPTS, "bfs_compare": False})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    from homeassistant.helpers import entity_registry as er
    reg = er.async_get(hass)
    assert reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_bfs_dose_rate") is None
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_options_snow_and_station(hass):
    hass.states.async_set("sensor.schneehoehe", "0", {"unit_of_measurement": "cm"})
    entry, mgr, feed = await setup(hass)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {**OPTS, "bfs_compare": True, "bfs_station": "12ab"})
    assert r["type"] == "form" and r["errors"] == {"bfs_station": "invalid_station"}, r
    with patch.object(bfs, "_get", side_effect=bfs.BfsError("offline")):
        r = await hass.config_entries.options.async_configure(r["flow_id"], {**OPTS, "bfs_compare": False,
                                                                              "bfs_station": " 031 020 004 ",
                                                                              "snow_entity": "sensor.schneehoehe"})
        assert r["type"] == "create_entry", r
        await hass.async_block_till_done()
    assert entry.options["bfs_station"] == "031020004" and entry.options["snow_entity"] == "sensor.schneehoehe"
    mgr = entry.runtime_data
    assert mgr.snow_entity == "sensor.schneehoehe" and not mgr._snow_now()
    hass.states.async_set("sensor.schneehoehe", "12", {"unit_of_measurement": "cm"})
    await hass.async_block_till_done()
    assert mgr._snow_now() and mgr.dose_summary()["snow"] is True
    for state, dom, exp in (("on", "binary_sensor", True), ("snowy", "weather", True), ("rainy", "weather", False),
                            ("unknown", "sensor", False)):
        hass.states.async_set(f"{dom}.x", state)
        assert mgr._is_snow(hass.states.get(f"{dom}.x")) is exp
    from custom_components.radiacode_analysis.diagnostics import async_get_config_entry_diagnostics
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert "snow_entity" not in diag["options"] and "bfs_station" not in diag["options"] and diag["snow_entity_set"]
    assert "031020004" not in str(diag), [k for k in diag if "031020004" in str(diag[k])]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_tracks_import_webhook_and_delete(hass, hass_ws_client, hass_client, hass_client_no_auth):
    entry, mgr, feed = await setup(hass)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    anon = await hass_client_no_auth()
    data = synth.track_text("Spaziergang", 240)
    fd = FormData()
    fd.add_field("file", data, filename="Spaziergang.rctrk")
    r = await client.post(f"/api/{DOMAIN}/import", data=fd)
    body = await r.json()
    assert r.status == 200 and body["results"][0]["tracks"], body
    tid = body["results"][0]["tracks"][0]
    iid = body["results"][0]["id"]
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/tracks"})
    m = await ws.receive_json()
    res = m["result"]
    assert m["success"] and len(res["tracks"]) == 1 and res["days"][0]["tracks"] == 1, res
    trk = res["tracks"][0]
    assert trk["id"] == tid and trk["points"] + sum(trk["removed"].values()) == 240 and trk["km"] > 0 and "key" not in trk
    n240 = trk["points"]
    assert res["webhook"]["path"].startswith("/api/webhook/") and len(res["webhook"]["id"]) == 32
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/track_get", "track_id": tid})
    m = await ws.receive_json()
    assert m["success"] and len(m["result"]["points"]) == n240 and len(m["result"]["points"][0]) == 5
    assert m["result"]["summary"]["dose_max"] >= 0.17
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/track_grid", "level": 0})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["cells"] and m["result"]["tracks"] == 1 and m["result"]["size_m"] == 15
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/track_grid", "start": time.time() + 86400, "level": 3})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["cells"] == [] and m["result"]["tracks"] == 0
    await ws.send_json({"id": 5, "type": f"{DOMAIN}/track_get", "track_id": "../../x"})
    assert not (await ws.receive_json())["success"]
    await ws.send_json({"id": 50, "type": f"{DOMAIN}/import_get", "import_id": iid})
    m = await ws.receive_json()
    assert m["result"]["tracks"] == [tid]

    path = res["webhook"]["path"]
    n_imp = len(mgr.data["imports"])
    fd = FormData()
    fd.add_field("file", data, filename="Spaziergang.rctrk")
    r = await anon.post(path, data=fd)
    txt = await r.text()
    assert r.status == 200 and "Schon vorhanden: Spaziergang" in txt, txt
    assert len(mgr.data["imports"]) == n_imp
    longer = synth.track_text("Spaziergang", 300)
    r = await anon.post(path + "?name=lang.rctrk&lang=en", data=longer)
    txt = await r.text()
    assert r.status == 200 and txt.startswith("Imported: Spaziergang") and "km" in txt, txt
    n300 = mgr.data["tracks"][0]["points"]
    assert len(mgr.data["tracks"]) == 1 and n300 > n240 and mgr.data["tracks"][0]["id"] == tid
    r = await anon.post(path, data=b"garbage")
    assert r.status == 422 and "upload" in await r.text()
    r = await anon.post(path, data=b"")
    assert r.status == 400
    other = re.sub(rb"(?m)^(\d{18})", lambda mm: str(int(mm.group(1)) + 36000000000).encode(), synth.track_text("Zweite", 100))
    r = await anon.post(path + "?name=b.rctrk", data=other)
    assert r.status == 200
    assert len(mgr.data["tracks"]) == 2
    n100 = next(t["points"] for t in mgr.data["tracks"] if t["name"] == "Zweite")

    old = mgr._webhook_id
    await ws.send_json({"id": 60, "type": f"{DOMAIN}/webhook_renew"})
    m = await ws.receive_json()
    assert m["success"] and m["result"]["id"] != old, m
    handlers = hass.data.get("webhook", {})
    assert old not in handlers and m["result"]["id"] in handlers
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    mgr = entry.runtime_data
    assert mgr._webhook_id == m["result"]["id"]

    mgr.data["tracks"] = []
    for imp in mgr.data["imports"]:
        imp.pop("tracks", None)
    mgr.data["tracks_version"] = None
    await mgr._migrate_tracks()
    assert len(mgr.data["tracks"]) == 2 and mgr.data["tracks_version"] == 1
    assert sorted(t["points"] for t in mgr.data["tracks"]) == sorted([n100, n300])
    await ws.send_json({"id": 70, "type": f"{DOMAIN}/import_delete", "import_id": iid})
    assert (await ws.receive_json())["success"]
    assert all(t["import_id"] != iid for t in mgr.data["tracks"])
    tid2 = mgr.data["tracks"][0]["id"]
    await ws.send_json({"id": 80, "type": f"{DOMAIN}/track_delete", "track_id": tid2})
    assert (await ws.receive_json())["success"]
    assert all(t["id"] != tid2 for t in mgr.data["tracks"])
    await ws.send_json({"id": 90, "type": f"{DOMAIN}/track_delete", "track_id": tid2})
    assert not (await ws.receive_json())["success"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert mgr.data.get("webhook_id") not in hass.data.get("webhook", {})


async def test_report_sections_texts(hass):
    ctx = {"name": "Probe", "device": "RC-110", "started": "2026-12-26T10:00:00+01:00", "ended": "2026-12-26T11:00:00+01:00",
           "elapsed": 3600, "status": {"de": "fertig", "en": "finished"}, "background": {"de": "x", "en": "x"},
           "result": {"summary": {"de": "Iod-131", "en": "Iodine-131"}, "nuclides": [],
                      "decay": [{"key": "I-131", "name": {"de": "Iod-131", "en": "Iodine-131"}, "half_life_s": 693377.0,
                                 "seconds": 86400, "until": "2026-12-27T11:00:00+01:00"}]},
           "activity": None, "calibration": None, "calibrate": None, "error": None, "energies": None, "sample": None,
           "expected": None, "version": "2.1.0", "created": "2026-12-26T12:00:00+01:00"}
    for lang, words in (("de", ["Abklingprognose", "Halbwertszeit", "8,0 d"]), ("en", ["Decay forecast", "Half-life", "8.0 d"])):
        txt = pdf_text(report.build_report(ctx, lang))
        for w in words:
            assert w in txt, (lang, w, txt)


def test_map_tiles_send_referrer():
    card = (Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN / "frontend" / "radiacode-analyse-card.js").read_text("utf-8")
    layers = re.findall(r'L\.tileLayer\("[^"]+", \{([^\n]*)', card)
    assert len(layers) == 2 and all('referrerPolicy: "strict-origin-when-cross-origin"' in x for x in layers), layers


def test_review_fixes_units():
    from custom_components.radiacode_analysis import importers
    d = stats.DoseTracker({}, TZ)
    t0 = 1798300000.0
    assert not any(d.add(t0 + i * 150, 0.1, True) for i in range(5))
    d = stats.DoseTracker({}, TZ)
    assert sum(d.add(t0 + i * 150, 0.1, True, max_gap=375) for i in range(5)) == 4
    d.add(t0 + 10 * 86400, 0.1, True)
    assert d.add(t0 + 700, 0.1, True) is False and d.d["last"] == t0 + 700
    assert d.add(t0 + 705, 0.1, True)
    feats = [{"properties": {"kenn": "031020004", "name": "Fern", "site_status": 1, "value": 0.1, "end_measure": "2026-12-27T00:00:00Z"},
              "geometry": {"coordinates": [10.0, 54.0]}}]
    assert bfs.nearest(feats, 50.0, 8.0) is None and bfs.nearest(feats, 53.9, 10.0)["kenn"] == "031020004"
    with pytest.raises(importers.ImportError_):
        importers.parse_file("x.zip", b"PK\x03\x04broken")
    with pytest.raises(importers.ImportError_):
        importers.parse_file("x.gpx", b'<gpx><trk><trkseg><trkpt lon="8"><ele>0.1</ele></trkpt></trkseg></trk></gpx>')
    assert importers._track(123, 456, [])["name"] == "123"


async def test_review_fixes_ha(hass, hass_ws_client, hass_client, hass_client_no_auth, hass_read_only_access_token):
    entry, mgr, feed = await setup(hass)
    anon = await hass_client_no_auth()
    path = mgr.webhook_info()["path"]
    fd = FormData()
    fd.add_field("file", b"PK\x03\x04broken", filename="kaputt.zip")
    r = await anon.post(path, data=fd)
    txt = await r.text()
    assert r.status == 422 and "kaputt.zip" in txt and txt.strip(), txt
    ro = await hass_ws_client(hass, hass_read_only_access_token)
    await ro.send_json({"id": 1, "type": f"{DOMAIN}/tracks"})
    m = await ro.receive_json()
    assert m["success"] and m["result"]["webhook"] is None
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/tracks"})
    m = await ws.receive_json()
    assert m["result"]["webhook"]["path"] == path
    client = await hass_client()
    fd = FormData()
    fd.add_field("file", synth.track_text("Eins", 120), filename="eins.rctrk")
    r = await client.post(f"/api/{DOMAIN}/import", data=fd)
    res = (await r.json())["results"][0]
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/import_get", "import_id": res["id"]})
    m = await ws.receive_json()
    assert m["result"]["track_map"] == {"0": res["tracks"][0]}
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
