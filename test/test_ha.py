import json
import time
from datetime import datetime, timedelta

import numpy as np
import pytest

import rc
import synth
from aiohttp import FormData

from homeassistant.helpers import device_registry as dr, entity_registry as er
from hacompat import MockConfigEntry

DOMAIN = "radiacode_analysis"
SPEC = "sensor.radiacode_110_spectrum"
S = synth.background()
CS_XML = synth.radiacode_xml("Cs137", synth.counts(synth.sample_rate("Cs-137", 40.0), 600, 5), 600)


def attrs(counts, duration, t):
    return {"channels": [int(x) for x in counts], "duration_s": duration, "channel_count": 1024,
            "calibration_a0": S["a0"], "calibration_a1": S["a1"], "calibration_a2": S["a2"],
            "truncated": False, "acquired_at": datetime.fromtimestamp(t).astimezone().isoformat()}


async def setup_radiacode(hass):
    return None


KEYS = {"analyse": "analysis", "laufende": "live", "energiekorrektur": "gain", "messung": "measurement",
        "kunstliches": "artificial", "verbindung": "connection", "alarm": "alarm"}


def dev_of(hass, entry):
    reg = er.async_get(hass)
    did = next(e.device_id for e in reg.entities.values() if e.config_entry_id == entry.entry_id and e.device_id)
    return dr.async_get(hass).async_get(did)


def ent(hass, domain, part):
    key = KEYS[part]
    reg = er.async_get(hass)
    ids = [e.entity_id for e in reg.entities.values() if e.platform == DOMAIN and e.domain == domain
           and e.unique_id.endswith("_" + key)]
    assert ids, f"{domain} {key} fehlt"
    return hass.states.get(ids[0])


async def test_full(hass, hass_ws_client, hass_client, tmp_path):
    import shutil
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    hass.config.language = "de"
    await setup_radiacode(hass)
    counts = np.asarray(S["channels"], float)
    dur = float(S["duration_s"])
    t0 = time.time() - 44 * 180 - 60
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t0))

    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["type"] == "form", r
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"address": rc.ADDR.lower(), "name": "Radiacode 110",
                                                                       "live_window_min": 30, "analysis_interval_min": 10,
                                                                       "retention_days": 90})
    assert r["type"] == "create_entry", r
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    mgr = entry.runtime_data
    assert mgr.model == "RC-110" and mgr.serial == "RC-110-000000"
    dev = dev_of(hass, entry)
    assert dev.name == "Radiacode 110" and dev.manufacturer == "Radiacode" and dev.model == "RC-110", dev
    assert entry.data == {"address": rc.ADDR, "name": "Radiacode 110"} and entry.unique_id == rc.ADDR
    assert entry.title == "Radiacode Analyse – Radiacode 110", entry.title
    st = ent(hass, "sensor", "analyse")
    print("Analyse:", st.state, st.attributes.get("category"))
    assert st.attributes["category"] == "natürlich"
    gain = ent(hass, "sensor", "energiekorrektur")
    print("Energiekorrektur:", gain.state)
    assert 0.3 < float(gain.state) < 1.6

    rate = counts / dur
    rng = np.random.default_rng(1)
    t = t0
    for i in range(20):
        t += 180; dur += 180
        counts = counts + rng.poisson(rate * 180)
        rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
        await hass.async_block_till_done()
    live = ent(hass, "sensor", "laufende")
    print("Live:", live.state, live.attributes.get("window_min"))
    art = ent(hass, "binary_sensor", "kunstliches")
    assert art.state == "off", art.attributes

    E = mgr.analyzer.apply_cal(np.asarray([S["a0"] + S["a1"] * c + S["a2"] * c * c for c in range(1024)]),
                               mgr._cal()[0], mgr._cal()[1])
    sg = float(mgr.analyzer.fwhm(661.7)) / 2.355
    src = np.exp(-(E - 661.7) ** 2 / (2 * sg * sg)); src += 0.8 * (E < 470) * src.max() * 0.05
    src = src / src.sum() * 2.0
    for i in range(10):
        t += 180; dur += 180
        counts = counts + rng.poisson((rate + src) * 180)
        rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
        await hass.async_block_till_done()
    live = ent(hass, "sensor", "laufende")
    art = ent(hass, "binary_sensor", "kunstliches")
    print("Live mit Quelle:", live.state, "| Binär:", art.state, art.attributes)
    assert art.state == "on" and any("137" in n for n in art.attributes["nuclides"])

    for i in range(14):
        t += 180; dur += 180
        counts = counts + rng.poisson(rate * 180)
        rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
        await hass.async_block_till_done()
    art = ent(hass, "binary_sensor", "kunstliches")
    print("Nach Entfernen:", ent(hass, "sensor", "laufende").state, art.state)
    assert art.state == "off"

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    m = await ws.receive_json(); assert m["success"], m
    print("state keys:", sorted(m["result"].keys()))
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/spectrum"})
    m = await ws.receive_json(); assert m["success"] and len(m["result"]["counts"]) == 1023
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/spectrogram", "hours": 4})
    m = await ws.receive_json(); assert m["success"], m
    print("Spektrogramm-Zeilen:", len(m["result"]["rows"]), "Spalten:", len(m["result"]["rows"][0]), "Energien:", len(m["result"]["energies"]))
    assert len(m["result"]["rows"]) >= 40
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/lookup", "energy": 662})
    m = await ws.receive_json(); assert m["success"] and any(x["symbol"] == "Ba137m" or x["symbol"] == "Cs137" for x in m["result"]["lines"]), m
    await ws.send_json({"id": 5, "type": f"{DOMAIN}/nuclide_detail", "symbol": "Co60"})
    m = await ws.receive_json(); assert m["success"] and m["result"]["name"] == "Co-60"
    await ws.send_json({"id": 6, "type": f"{DOMAIN}/library"})
    m = await ws.receive_json(); assert m["success"] and len(m["result"]) > 30

    await ws.send_json({"id": 7, "type": f"{DOMAIN}/measurement_start", "name": "Testprobe"})
    m = await ws.receive_json(); assert m["success"], m
    sg1, sg2 = float(mgr.analyzer.fwhm(1173.2)) / 2.355, float(mgr.analyzer.fwhm(1332.5)) / 2.355
    co = np.exp(-(E - 1173.2) ** 2 / (2 * sg1 ** 2)) / sg1 + np.exp(-(E - 1332.5) ** 2 / (2 * sg2 ** 2)) / sg2
    co = co / co.sum() * 3.0
    for i in range(8):
        t += 150; dur += 150
        counts = counts + rng.poisson((rate + co) * 150)
        rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
        await hass.async_block_till_done()
    ms = ent(hass, "sensor", "messung")
    print("Messung läuft:", ms.state, ms.attributes.get("summary"))
    await ws.send_json({"id": 8, "type": f"{DOMAIN}/measurement_stop"})
    m = await ws.receive_json(); assert m["success"], m
    print("Messung fertig:", m["result"])
    names = [n["de"] for n in m["result"]["nuclides"]] + [n["en"] for n in m["result"]["nuclides"]]
    assert "Kobalt-60" in names and "Cobalt-60" in names, names
    await ws.send_json({"id": 9, "type": f"{DOMAIN}/measurement_get", "measurement_id": m["result"]["id"]})
    m2 = await ws.receive_json(); assert m2["success"] and m2["result"]["result"]["nuclides"]

    client = await hass_client()
    fd = FormData()
    fd.add_field("file", CS_XML, filename="Cs137_b.xml")
    fd.add_field("file", synth.track_text("walk"), filename="walk.rctrk")
    resp = await client.post(f"/api/{DOMAIN}/import", data=fd)
    body = await resp.json()
    print("Import:", resp.status, body)
    assert resp.status == 200 and len(body["results"]) == 2
    assert "Cäsium-137" in body["results"][0]["summary"]["de"] and "Cesium-137" in body["results"][0]["summary"]["en"]
    await ws.send_json({"id": 10, "type": f"{DOMAIN}/import_get", "import_id": body["results"][1]["id"]})
    m = await ws.receive_json(); assert m["success"] and m["result"]["items"][0]["kind"] == "track"

    bgd = mgr.data["background"]["duration"]
    t += 4 * 3600; dur += 4 * 3600
    counts = counts + rng.poisson(rate * 4 * 3600)
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
    await hass.async_block_till_done()
    assert mgr.data["background"]["duration"] == bgd, "Lücke darf nicht in den Hintergrund"
    t += 180; dur += 180
    counts = counts + rng.poisson(rate * 180)
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
    await hass.async_block_till_done()
    assert mgr.data["background"]["duration"] == bgd + 180

    await ws.send_json({"id": 200, "type": f"{DOMAIN}/spectrogram", "hours": 720})
    m = await ws.receive_json(); assert m["success"] and len(m["result"]["rows"]) > 0, str(m)[:600]

    sw = ent(hass, "switch", "verbindung")
    assert sw.state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": sw.entity_id}, blocking=True)
    await hass.async_block_till_done()
    assert mgr.data["disconnected"] is True and mgr.coordinator.user_disconnected
    assert hass.states.get(sw.entity_id).state == "off"
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.coordinator.user_disconnected, "Trennen muss einen Neustart überdauern"
    assert hass.states.get(sw.entity_id).state == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": sw.entity_id}, blocking=True)
    await hass.async_block_till_done()
    assert not entry.runtime_data.coordinator.user_disconnected and hass.states.get(sw.entity_id).state == "on"

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    mgr2 = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    assert mgr2.data["measurements"] and mgr2.data["imports"] and mgr2.data["background"]
    print("Hintergrund h:", round(mgr2.data["background"]["duration"] / 3600, 1))
    await mgr2.reset_background()
    assert mgr2.data["background"]["duration"] == 0.0 and mgr2.live["ok"] is False
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_refresh_stale_and_reset(hass, hass_ws_client):
    import shutil
    from homeassistant.core import SupportsResponse
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    hass.config.language = "de"
    await setup_radiacode(hass)
    counts = np.asarray(S["channels"], float)
    dur = float(S["duration_s"])
    t0 = time.time() - 600
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t0))
    cur = {"counts": counts.copy(), "dur": dur}

    async def get_spectrum(call):
        return {"duration_s": cur["dur"], "channel_count": 1024, "total_counts": int(cur["counts"].sum()),
                "calibration": {"a0": S["a0"], "a1": S["a1"], "a2": S["a2"]}, "truncated": False,
                "channels": [int(x) for x in cur["counts"]]}
    rc.on_get_spectrum(get_spectrum)
    entry = rc.entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mgr = entry.runtime_data
    rate = counts / dur
    cur["counts"] = cur["counts"] + np.random.default_rng(3).poisson(rate * 60); cur["dur"] += 60
    m = await mgr.start_measurement("Stale-Test", None)
    assert mgr.spectrum["duration"] == cur["dur"]
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t0 + 30))
    await hass.async_block_till_done()
    assert mgr.data["active_measurement"] is not None
    small = np.random.default_rng(4).poisson(rate * 120).astype(float)
    rc.push_state(hass, str(int(small.sum())), attrs(small, 120.0, time.time() + 5))
    await hass.async_block_till_done()
    assert mgr.data["active_measurement"] is None
    last = mgr.data["measurements"][0]
    print("nach Zurücksetzen:", last["status"], last["error"])
    assert last["status"] == "abgebrochen" and "zurückgesetzt" in last["error"]["de"]
    assert mgr.data["background"]["duration"] >= dur
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_away_and_sticky_error(hass):
    import shutil
    from homeassistant.core import SupportsResponse
    from homeassistant.exceptions import HomeAssistantError
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    hass.config.language = "de"
    await setup_radiacode(hass)
    counts = np.asarray(S["channels"], float)
    dur = float(S["duration_s"])
    rate = counts / dur
    rng = np.random.default_rng(7)
    t = time.time() - 6 * 3600
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
    calls = {"n": 0, "fail": 0}

    async def get_spectrum(call):
        calls["n"] += 1
        if calls["fail"] > 0:
            calls["fail"] -= 1
            raise HomeAssistantError("Spectrum read failed: Incomplete response to RadiaCode command 0x0826")
        return {"duration_s": dur, "channel_count": 1024, "total_counts": int(counts.sum()),
                "calibration": {"a0": S["a0"], "a1": S["a1"], "a2": S["a2"]}, "truncated": False,
                "channels": [int(x) for x in counts]}
    rc.on_get_spectrum(get_spectrum)
    entry = rc.entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mgr = entry.runtime_data
    await mgr.reset_background()

    def step(seconds, extra=None):
        nonlocal counts, dur, t
        add = rng.poisson(rate * seconds).astype(float)
        if extra is not None:
            add += extra
        counts = counts + add; dur += seconds; t += seconds
        rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))

    for _ in range(20):
        step(180); await hass.async_block_till_done()
    assert mgr.live["ok"] is False and mgr.live.get("waiting_for_background")
    assert 1700 <= mgr.live["window_s"] <= 1900, mgr.live
    bg_before = mgr.data["background"]["duration"]
    cs = np.zeros(len(counts)); e = S["a0"] + S["a1"] * np.arange(len(counts)) + S["a2"] * np.arange(len(counts)) ** 2
    cs[np.argmin(abs(e - 662))] = 50000
    rc.push_state(hass, "unavailable", {})
    await hass.async_block_till_done()
    step(5 * 3600, cs); await hass.async_block_till_done()
    bg = mgr.data["background"]
    assert bg["duration"] == bg_before, "Unterwegs-Zeit darf nicht in den Hintergrund"
    assert np.asarray(bg["counts"]).sum() < counts.sum() - 40000
    assert mgr.rows[-1][4] == "gap" and not mgr.rows[-1][3]
    for _ in range(4):
        step(150); await hass.async_block_till_done()
    assert mgr.live.get("window_s", 0) <= 650, mgr.live
    calls["fail"] = 1
    import custom_components.radiacode_analysis.manager as mm
    orig_sleep = mm.asyncio.sleep
    async def fast(s): await orig_sleep(0)
    mm.asyncio.sleep = fast
    try:
        assert await mgr.refresh_from_device() is True
        assert mgr.last_error is None and calls["n"] == 2
        calls["fail"] = 2
        assert await mgr.refresh_from_device() is False
        assert mgr.last_error and "fehlgeschlagen" in mgr.last_error["de"] and "failed" in mgr.last_error["en"]
    finally:
        mm.asyncio.sleep = orig_sleep
    print("Fehlertext:", mgr.last_error)
    step(180); await hass.async_block_till_done()
    assert mgr.last_error is None
    last_t = mgr.spectrum["t"]
    rc.push_state(hass, "unavailable", {})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    mgr = entry.runtime_data
    assert mgr.spectrum is not None and abs(mgr.spectrum["t"] - last_t) < 1
    assert mgr.longterm and mgr.longterm.get("ok"), mgr.longterm
    assert mgr.current_spectrum()["counts"]
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def _xml(serial, model, coeffs, seconds, counts):
    pts = "\n".join(f"<DataPoint>{int(x)}</DataPoint>" for x in counts)
    return f"""<?xml version="1.0"?>
<ResultDataFile><FormatVersion>120920</FormatVersion><ResultDataList><ResultData>
<DeviceConfigReference><Name>RadiaCode-{model}</Name></DeviceConfigReference>
<SampleInfo><Name><![CDATA[Hintergrund Keller]]></Name><Note><![CDATA[]]></Note></SampleInfo>
<BackgroundSpectrumFile></BackgroundSpectrumFile>
<StartTime>2026-12-20T08:00:00</StartTime><EndTime>2026-12-20T18:00:00</EndTime>
<EnergySpectrum><NumberOfChannels>1024</NumberOfChannels><ChannelPitch>1</ChannelPitch>
<SpectrumName><![CDATA[Hintergrund Keller]]></SpectrumName><Comment></Comment><SerialNumber>{serial}</SerialNumber>
<EnergyCalibration><PolynomialOrder>2</PolynomialOrder><Coefficients>
<Coefficient>{coeffs[0]}</Coefficient><Coefficient>{coeffs[1]}</Coefficient><Coefficient>{coeffs[2]}</Coefficient>
</Coefficients></EnergyCalibration><MeasurementTime>{seconds}</MeasurementTime>
<Spectrum>{pts}</Spectrum></EnergySpectrum></ResultData></ResultDataList></ResultDataFile>""".encode()


async def test_background_from_saved(hass, hass_ws_client):
    import shutil
    from homeassistant.core import SupportsResponse
    from homeassistant.exceptions import HomeAssistantError
    from custom_components.radiacode_analysis import processing
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    hass.config.language = "de"
    await setup_radiacode(hass)
    counts = np.asarray(S["channels"], float)
    dur = float(S["duration_s"])
    rate = counts / dur
    rng = np.random.default_rng(11)
    t = time.time() - 30 * 3600
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
    cur = {}

    async def get_spectrum(call):
        return {"duration_s": dur, "channel_count": 1024, "total_counts": int(counts.sum()),
                "calibration": {"a0": S["a0"], "a1": S["a1"], "a2": S["a2"]}, "truncated": False,
                "channels": [int(x) for x in counts]}
    rc.on_get_spectrum(get_spectrum)
    entry = rc.entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mgr = entry.runtime_data
    assert mgr.data["background"]["mode"] == "auto"

    async def step(seconds, n=1, extra=None):
        nonlocal counts, dur, t
        for _ in range(n):
            add = rng.poisson(rate * seconds).astype(float)
            if extra is not None:
                add += extra
            counts = counts + add; dur += seconds; t += seconds
            rc.push_state(hass, str(int(counts.sum())), attrs(counts, dur, t))
            await hass.async_block_till_done()

    await step(180, 20)
    auto_dur = mgr.data["background"]["duration"]

    e = mgr._own_energies(1023)
    c = counts[:-1]
    same, note = processing.rebin_counts(c, e, e)
    assert note is None and np.array_equal(same, c)
    moved, note = processing.rebin_counts(c, e * 0.98, e)
    assert abs(moved.sum() - c.sum()) / c.sum() < 1e-4 and "umgerechnet" in note["de"] and "converted" in note["en"]
    pk = lambda c: e[np.argmax(np.where((e > 1350) & (e < 1550), c, 0))]  # noqa: E731
    assert abs(pk(moved) - 0.98 * pk(c)) < 8, (pk(moved), pk(c))

    saved = await mgr.save_spectrum("device")
    assert saved["saved"] == "device" and mgr.data["imports"][0]["id"] == saved["id"]
    r = await mgr.set_background("import", saved["id"], 0, "spectrum", "fixed")
    act, prev = mgr.data["background"], mgr.data["background_prev"]
    assert act["mode"] == "fixed" and act["source"]["id"] == saved["id"] and not r["notes"]
    assert prev["mode"] == "auto" and prev["duration"] == auto_dur
    fixed_dur = act["duration"]
    await step(180, 10)
    assert mgr.data["background"]["duration"] == fixed_dur, "fester Hintergrund bleibt unverändert"
    assert mgr.data["background_prev"]["duration"] == auto_dur + 1800, "vorheriger sammelt weiter"
    assert mgr.live["ok"] is True, mgr.live
    print("Live mit festem Hintergrund:", mgr.live["summary"])
    st = mgr.state()
    assert st["background"]["source"]["name"]["de"].startswith("Gerätespektrum") and st["background_prev"]["mode"] == "auto"

    await mgr.restore_previous_background()
    assert mgr.data["background"]["mode"] == "auto" and mgr.data["background"]["duration"] == auto_dur + 1800
    assert mgr.data["background_prev"]["mode"] == "fixed"

    a = (S["a0"], S["a1"] * 1.03, S["a2"])
    e_imp = a[0] + a[1] * np.arange(1024) + a[2] * np.arange(1024) ** 2
    e_dev = S["a0"] + S["a1"] * np.arange(1024) + S["a2"] * np.arange(1024) ** 2
    imp_counts = rng.poisson(np.interp(e_imp, e_dev[:-1], rate[:-1], right=0.0) * (e_imp[1] - e_imp[0])
                             / (e_dev[1] - e_dev[0]) * 36000)
    ent_imp = await mgr.import_file("keller.xml", _xml("RC-110-000000", "110", a, 36000, imp_counts))
    r = await mgr.set_background("import", ent_imp["id"], 0, "spectrum", "continue")
    act = mgr.data["background"]
    assert act["mode"] == "auto" and act["source"]["kind"] == "import" and r["notes"], r
    print("Hinweis:", r["notes"])
    inside = imp_counts[:-1][e_imp[:-1] < e_dev[-2]].sum()
    assert abs(sum(act["counts"]) - inside) / inside < 0.01, (sum(act["counts"]), inside)
    k40 = lambda x: e[np.argmax(np.where((e > 1380) & (e < 1540), np.asarray(x, float)[:1023], 0))]  # noqa: E731
    assert abs(k40(act["counts"]) - k40(counts)) < 25, (k40(act["counts"]), k40(counts))
    assert mgr.data["background_prev"]["mode"] == "auto", "automatischer bleibt als vorheriger erhalten"
    d0 = act["duration"]
    await step(180, 10)
    assert mgr.data["background"]["duration"] == d0 + 1800, "Startwert sammelt weiter"
    assert mgr.live["ok"] is True, mgr.live

    short = await mgr.import_file("Cs137_b.xml", CS_XML)
    with pytest.raises(HomeAssistantError, match="zu kurz"):
        await mgr.set_background("import", short["id"], 0)
    other = await mgr.import_file("rc102.xml", _xml("RC-102-001272", "102", (-6.38, 2.366, 4.4e-4), 36000, imp_counts))
    with pytest.raises(HomeAssistantError, match="anderer Detektor"):
        await mgr.set_background("import", other["id"], 0)

    m = await mgr.start_measurement("Leerprobe", None)
    with pytest.raises(HomeAssistantError, match="Probenmessung"):
        await mgr.set_background("import", saved["id"], 0)
    await step(180, 24)
    done = await mgr.stop_measurement()
    r = await mgr.set_background("measurement", done["id"], 0, "spectrum", "fixed")
    assert mgr.data["background"]["source"]["kind"] == "measurement" and 4000 < mgr.data["background"]["duration"] < 4600

    await mgr.reset_background()
    assert mgr.data["background"]["duration"] == 0 and mgr.data["background_prev"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    mgr = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    assert mgr.data["background_prev"] is not None

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/background_restore"})
    res = await ws.receive_json(); assert res["success"], res
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/background_set", "source": "import", "ref_id": saved["id"],
                        "mode": "fixed"})
    res = await ws.receive_json(); assert res["success"], res
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/spectrum_save", "what": "background"})
    res = await ws.receive_json(); assert res["success"] and res["result"]["saved"] == "background", res
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/background_set", "source": "import", "ref_id": short["id"]})
    res = await ws.receive_json(); assert not res["success"] and "zu kurz" in res["error"]["message"], res
    await ws.send_json({"id": 41, "type": f"{DOMAIN}/background_set", "source": "import", "ref_id": short["id"],
                        "lang": "en"})
    res = await ws.receive_json(); assert not res["success"] and "too short" in res["error"]["message"], res
    await ws.send_json({"id": 50, "type": f"{DOMAIN}/state"})
    res = await ws.receive_json(); assert res["success"], res
    await ws.send_json({"id": 60, "type": f"{DOMAIN}/import_get", "import_id": ent_imp["id"]})
    res = await ws.receive_json(); assert res["success"], res
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_english_names(hass):
    import shutil
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    hass.config.language = "en"
    await setup_radiacode(hass)
    counts = np.asarray(S["channels"], float)
    rc.push_state(hass, str(int(counts.sum())), attrs(counts, float(S["duration_s"]), time.time() - 600))
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"address": rc.ADDR.lower(), "name": "Radiacode 110",
                                                                       "live_window_min": 30, "analysis_interval_min": 10,
                                                                       "retention_days": 90})
    assert r["type"] == "create_entry", r
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.title == "Radiacode Analysis – Radiacode 110", entry.title
    dev = dev_of(hass, entry)
    assert dev.name == "Radiacode 110", dev.name
    st = ent(hass, "sensor", "analyse")
    assert st.state == "Natural background", st.state
    assert st.attributes["friendly_name"] == "Radiacode 110 Analysis", st.attributes["friendly_name"]
    assert ent(hass, "binary_sensor", "kunstliches").attributes["friendly_name"].endswith("Artificial nuclide detected")
    assert ent(hass, "sensor", "messung").state == "ready"
    from custom_components.radiacode_analysis.diagnostics import async_get_config_entry_diagnostics
    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diag)
    assert diag["version"] and diag["model"] == "RC-110" and diag["analysis"]["category"] == "natürlich", diag
    assert "RC-110-000000" not in text and '"lat"' not in text and rc.ADDR not in text, text
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
