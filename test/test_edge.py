import io
import json
import time
import zipfile

import numpy as np
import pytest

import rc
import synth
from aiohttp import FormData

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from test_ha import DOMAIN, SPEC, S, attrs, ent, setup_radiacode

RATE = np.asarray(S["channels"], float) / float(S["duration_s"])


@pytest.fixture(autouse=True)
def clean_data(hass):
    import shutil
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    yield


class Feed:
    def __init__(self, hass, t0=None, address=rc.ADDR):
        self.hass = hass
        self.address = address
        self.counts = np.asarray(S["channels"], float)
        self.dur = float(S["duration_s"])
        self.t = t0 or time.time() - 300
        self.rng = np.random.default_rng(3)

    def push(self):
        rc.push_state(self.hass, str(int(self.counts.sum())), attrs(self.counts, self.dur, self.t), address=self.address)

    async def step(self, seconds=180, extra=None):
        mean = RATE * seconds
        if extra is not None:
            mean = mean + np.append(extra, 0.0) * seconds
        self.counts = self.counts + self.rng.poisson(mean)
        self.dur += seconds
        self.t += seconds
        self.push()
        await self.hass.async_block_till_done()

    async def reset_device(self, seconds=60):
        self.counts = self.rng.poisson(RATE * seconds).astype(float)
        self.dur = float(seconds)
        self.t += seconds
        self.push()
        await self.hass.async_block_till_done()


async def make_entry(hass, feed, opts=None):
    feed.push()
    entry = rc.entry(hass, opts)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def events(hass):
    seen = []
    hass.bus.async_listen(f"{DOMAIN}_measurement_finished", lambda e: seen.append(e.data))
    return seen


async def test_measurement_reset_on_device_aborts_once(hass):
    hass.config.language = "de"
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    mgr = entry.runtime_data
    seen = events(hass)
    await feed.step()
    await mgr.start_measurement("Probe", None)
    for _ in range(3):
        await feed.step(120, synth.sample_rate("Cs-137", 2.0)[:1023])
    bg_before = float(mgr.data["background"]["duration"])
    await feed.reset_device()
    await hass.async_block_till_done()
    assert mgr.data["active_measurement"] is None
    assert mgr.data["measurements"][0]["status"] == "abgebrochen"
    assert len(seen) == 1 and seen[0]["status"] == "abgebrochen", seen
    json.dumps(seen)
    assert float(mgr.data["background"]["duration"]) == bg_before
    await feed.step()
    await feed.step()
    assert float(mgr.data["background"]["duration"]) == bg_before + 360
    assert ent(hass, "sensor", "messung").state == "abgebrochen"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_stop_after_target_reached_saves_once(hass):
    hass.config.language = "en"
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    mgr = entry.runtime_data
    seen = events(hass)
    await feed.step()

    async def get_spectrum(call):
        await feed.step(130)
        return {"channels": [int(x) for x in feed.counts], "duration_s": feed.dur, "channel_count": 1024,
                "calibration": {"a0": S["a0"], "a1": S["a1"], "a2": S["a2"]}}
    from homeassistant.core import SupportsResponse
    rc.on_get_spectrum(get_spectrum)
    m = await mgr.start_measurement("Sample", 100)
    done = await mgr.stop_measurement()
    await hass.async_block_till_done()
    assert done["id"] == m["id"]
    assert [x["id"] for x in mgr.data["measurements"]].count(m["id"]) == 1
    assert len(seen) == 1 and seen[0]["name"] == "Sample", seen
    assert isinstance(seen[0]["summary"], str) and isinstance(seen[0]["nuclides"], list)
    with pytest.raises(HomeAssistantError):
        await mgr.stop_measurement()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_ids_cannot_escape_data_folder(hass, hass_ws_client, tmp_path):
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    mgr = entry.runtime_data
    secret = hass.config.path("secret.json.gz")
    import gzip
    with gzip.open(secret, "wt") as f:
        f.write('{"secret": 1}')
    ws = await hass_ws_client(hass)
    bad = ["../secret", "../../secret", "/etc/passwd", "a" * 12 + "/../x", "ABCDEF012345"]
    for i, b in enumerate(bad):
        await ws.send_json({"id": 10 + i, "type": f"{DOMAIN}/import_get", "import_id": b})
        r = await ws.receive_json()
        assert not r["success"], (b, r)
        await ws.send_json({"id": 30 + i, "type": f"{DOMAIN}/measurement_get", "measurement_id": b})
        r = await ws.receive_json()
        assert not r["success"], (b, r)
        await ws.send_json({"id": 50 + i, "type": f"{DOMAIN}/import_delete", "import_id": b})
        r = await ws.receive_json()
        assert not r["success"], (b, r)
    import os
    assert os.path.exists(secret)
    with pytest.raises(HomeAssistantError):
        await mgr.set_background("import", "../secret", 0)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_bad_uploads(hass, hass_client):
    hass.config.language = "de"
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    client = await hass_client()
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("a.txt", "kein Spektrum")
        zf.writestr("b.xml", synth.radiacode_xml("B", synth.counts(synth.sample_rate("Co-60", 30.0), 600, 2), 600))
    files = [("leer.xml", b""), ("kaputt.xml", b"<ResultDataFile><broken"), ("zufall.bin", bytes(range(256)) * 10),
             ("andere.xml", b"<?xml version='1.0'?><svg></svg>"), ("Grüße ü.zip", z.getvalue()),
             ("track.rctrk", b"Track: x\tRC\nTimestamp\tTime\n")]
    fd = FormData()
    for name, data in files:
        fd.add_field("file", data, filename=name)
    resp = await client.post(f"/api/{DOMAIN}/import?lang=en", data=fd)
    body = await resp.json()
    assert resp.status == 200, body
    res = {r["name"]: r for r in body["results"]}
    for name in ("leer.xml", "kaputt.xml", "zufall.bin", "andere.xml", "track.rctrk"):
        assert res[name].get("error"), (name, res[name])
        assert set(res[name]["error"]) == {"de", "en"}, res[name]
    assert not res["Grüße ü.zip"].get("error") and "60" in json.dumps(res["Grüße ü.zip"]["summary"]), res["Grüße ü.zip"]
    raw = FormData(quote_fields=False)
    raw.add_field("file", z.getvalue(), filename="Prüfstrahler Ä.zip")
    resp = await client.post(f"/api/{DOMAIN}/import", data=raw)
    body = await resp.json()
    assert resp.status == 200 and body["results"][0]["name"] == "Prüfstrahler Ä.zip", body
    resp = await client.post(f"/api/{DOMAIN}/import", data=FormData())
    assert resp.status == 400
    await hass.config_entries.async_unload(entry.entry_id)


async def test_options_reload_and_restart_during_measurement(hass):
    hass.config.language = "de"
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    mgr = entry.runtime_data
    await feed.step()
    m = await mgr.start_measurement("Langzeit", 900)
    await feed.step(300, synth.sample_rate("Am-241", 3.0)[:1023])
    hass.config_entries.async_update_entry(entry, options={"live_window_min": 20, "analysis_interval_min": 5,
                                                           "retention_days": 30})
    await hass.async_block_till_done()
    mgr2 = entry.runtime_data
    assert mgr2 is not mgr and mgr2.live_window == 1200 and mgr2.retention == 30
    assert mgr2.data["active_measurement"]["id"] == m["id"]
    for _ in range(3):
        await feed.step(300, synth.sample_rate("Am-241", 3.0)[:1023])
    assert mgr2.data["active_measurement"] is None
    last = mgr2.data["measurements"][0]
    assert last["id"] == m["id"] and last["status"] == "fertig"
    assert any(n["de"] == "Americium-241" for n in last["nuclides"]), last
    await hass.config_entries.async_unload(entry.entry_id)


async def test_two_devices_are_independent(hass, hass_ws_client):
    hass.config.language = "de"
    addr2 = "AA:BB:CC:DD:EE:02"
    feed1, feed2 = Feed(hass), Feed(hass, address=addr2)
    e1 = await make_entry(hass, feed1)
    feed2.push()
    e2 = rc.entry(hass, address=addr2, name="Radiacode 103", serial="RC-103-000001",
                  title="Radiacode Analyse – Radiacode 103")
    assert await hass.config_entries.async_setup(e2.entry_id)
    await hass.async_block_till_done()
    m1, m2 = e1.runtime_data, e2.runtime_data
    assert (m1.model, m2.model) == ("RC-110", "RC-103") and m1.serial != m2.serial
    await m2.reset_background()
    assert m2.data["background"]["duration"] == 0 and m1.data["background"]["duration"] > 0
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/state", "entry_id": e2.entry_id})
    r = await ws.receive_json()
    assert r["success"] and r["result"]["model"] == "RC-103"
    names = {s.attributes.get("friendly_name") for s in hass.states.async_all("binary_sensor")}
    assert "Radiacode 103 Künstliches Nuklid erkannt" in names, names
    await hass.config_entries.async_unload(e1.entry_id)
    await hass.config_entries.async_unload(e2.entry_id)


async def test_language_switch_updates_sensors(hass):
    hass.config.language = "de"
    await setup_radiacode(hass)
    feed = Feed(hass)
    entry = await make_entry(hass, feed)
    assert ent(hass, "sensor", "messung").state == "bereit"
    hass.config.language = "en"
    hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE, {})
    await feed.step()
    assert ent(hass, "sensor", "messung").state == "ready"
    assert ent(hass, "sensor", "analyse").state == "Natural background"
    await hass.config_entries.async_unload(entry.entry_id)
