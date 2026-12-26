import time
from dataclasses import replace
from unittest.mock import AsyncMock

import numpy as np
import pytest

import rc
import synth
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from hacompat import MockConfigEntry

from test_ha import S, attrs

DOMAIN = "radiacode_analysis"
ADDR = rc.ADDR


@pytest.fixture(autouse=True)
def clean_data(hass):
    import shutil
    shutil.rmtree(hass.config.path("radiacode_analysis"), ignore_errors=True)
    yield


def old_setup(hass, address=ADDR, disabled=False, with_device=True):
    old = MockConfigEntry(domain="radiacode", title="RC-110-004013", unique_id=address,
                          data={"address": address, "name": "RC-110-004013"},
                          options={"poll_interval": 7, "spectrum_interval": 120, "acknowledged_writes": True},
                          disabled_by=ConfigEntryDisabler.USER if disabled else None)
    old.add_to_hass(hass)
    dreg = dr.async_get(hass)
    dev = None
    if with_device:
        dev = dreg.async_get_or_create(config_entry_id=old.entry_id, identifiers={("radiacode", address)},
                                       connections={(dr.CONNECTION_BLUETOOTH, address)}, name="Radiacode 110",
                                       manufacturer="303Bryan", model="RC-110", serial_number="RC-110-004013")
    reg = er.async_get(hass)
    made = {}
    for domain, key, obj in (("sensor", "dose_rate", "radiacode_110_dose_rate"),
                             ("sensor", "spectrum", "radiacode_110_spectrum"),
                             ("sensor", "radiation_alarm", "radiacode_110_dose_rate_alarm"),
                             ("switch", "sound_on", "radiacode_110_sound"),
                             ("switch", "ble_connected", "radiacode_110_ble_connection"),
                             ("button", "spectrum_reset", "radiacode_110_reset_spectrum")):
        e = reg.async_get_or_create(domain, "radiacode", f"{address}-{key}", suggested_object_id=obj,
                                    device_id=dev.id if dev else None, config_entry=old, has_entity_name=True)
        made[key] = e.entity_id
    reg.async_update_entity(made["dose_rate"], name="Dosis Wohnzimmer")
    if hasattr(reg.async_get(made["dose_rate"]), "compat_name"):
        reg._async_update_entity(made["dose_rate"], compat_name="Dosis Wohnzimmer")
    if dev is not None:
        area = ar.async_get(hass).async_get_or_create("Wohnzimmer")
        dev = dreg.async_update_device(dev.id, area_id=area.id)
    return old, dev, made


async def test_v1_entry_migrates_and_takes_over_entities(hass):
    hass.config.language = "de"
    old, old_dev, made = old_setup(hass)
    reg = er.async_get(hass)
    v1 = MockConfigEntry(domain=DOMAIN, version=1, title="Radiacode Analyse – Radiacode 110",
                         unique_id=made["spectrum"],
                         data={"spectrum_entity": made["spectrum"], "source_entry_id": old.entry_id},
                         options={"live_window_min": 20, "analysis_interval_min": 10, "retention_days": 30})
    v1.add_to_hass(hass)
    dreg = dr.async_get(hass)
    svc = dreg.async_get_or_create(config_entry_id=v1.entry_id, identifiers={(DOMAIN, v1.entry_id)},
                                   name="Radiacode Analyse Radiacode 110")
    reg.async_get_or_create("sensor", DOMAIN, f"{v1.entry_id}_analysis", suggested_object_id="radiacode_analyse_analyse",
                            device_id=svc.id, config_entry=v1)
    counts = np.asarray(S["channels"], float)
    rc.push_state(hass, "x", attrs(counts, float(S["duration_s"]), time.time() - 300))
    assert await hass.config_entries.async_setup(v1.entry_id)
    await hass.async_block_till_done()
    assert v1.version == 2 and v1.unique_id == ADDR
    assert v1.data == {"address": ADDR, "name": "Radiacode 110", "serial": "RC-110-004013"}
    assert v1.options["live_window_min"] == 20 and v1.options["retention_days"] == 30
    assert v1.options["poll_interval"] == 7 and v1.options["spectrum_interval"] == 120
    assert v1.options["acknowledged_writes"] is True
    mgr = v1.runtime_data
    assert mgr.coordinator is None and mgr.serial == "RC-110-004013"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"old_integration_{v1.entry_id}")
    assert issue and issue.is_fixable and issue.translation_placeholders == {"name": "RC-110-004013"}
    assert reg.async_get("sensor.radiacode_analyse_analyse").device_id != svc.id
    assert dreg.async_get(svc.id) is None
    assert hass.states.get("sensor.radiacode_analyse_analyse") is not None

    from custom_components.radiacode_analysis.repairs import async_create_fix_flow
    flow = await async_create_fix_flow(hass, issue.issue_id, issue.data)
    flow.hass = hass
    r = await flow.async_step_init()
    assert r["type"] == FlowResultType.FORM and r["step_id"] == "confirm"
    r = await flow.async_step_confirm({})
    assert r["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(old.entry_id) is None
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"old_integration_{v1.entry_id}") is None
    mgr = v1.runtime_data
    assert mgr.coordinator is not None
    ours = dreg.async_get_device_by_identifier((DOMAIN, ADDR), v1.entry_id)
    assert ours and ours.serial_number == "RC-110-004013" and ours.manufacturer == "Radiacode"
    assert ours.id == old_dev.id and ours.area_id == old_dev.area_id and ours.identifiers == {(DOMAIN, ADDR)}
    assert reg.async_get("sensor.radiacode_analyse_analyse").device_id == ours.id
    for key in ("dose_rate", "spectrum", "radiation_alarm", "sound_on", "spectrum_reset"):
        e = reg.async_get(made[key])
        assert e is not None and e.platform == DOMAIN and e.config_entry_id == v1.entry_id, (key, e)
        assert e.unique_id == f"{ADDR}-{key}" and e.device_id == ours.id
        assert hass.states.get(made[key]) is not None, key
    assert reg.async_get(made["ble_connected"]) is None
    assert reg.async_get(made["dose_rate"]).name == "Dosis Wohnzimmer"
    assert hass.states.get(made["dose_rate"]).attributes["friendly_name"] == "Dosis Wohnzimmer"
    assert hass.states.get(made["sound_on"]).attributes["friendly_name"] == "Radiacode 110 Ton"
    assert len([e for e in reg.entities.values() if e.platform == DOMAIN and e.unique_id.endswith("-dose_rate")]) == 1
    assert len([d for d in dreg.devices if (DOMAIN, ADDR) in d.identifiers]) == 1
    await hass.config_entries.async_unload(v1.entry_id)
    await hass.async_block_till_done()


async def test_disabled_old_entry_still_frees_entity_ids(hass):
    hass.config.language = "de"
    old, _dev, made = old_setup(hass, disabled=True)
    e = rc.entry(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    mgr = e.runtime_data
    assert mgr.coordinator is not None
    reg = er.async_get(hass)
    mine = reg.async_get_entity_id("sensor", DOMAIN, f"{ADDR}-dose_rate")
    assert mine and mine != made["dose_rate"]
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"old_integration_{e.entry_id}")
    assert issue is not None
    from custom_components.radiacode_analysis.migrate import async_take_over
    moved = await async_take_over(hass, e)
    assert moved == 5
    await hass.config_entries.async_reload(e.entry_id)
    await hass.async_block_till_done()
    assert reg.async_get_entity_id("sensor", DOMAIN, f"{ADDR}-dose_rate") == made["dose_rate"]
    assert reg.async_get(mine) is None
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"old_integration_{e.entry_id}") is None
    await hass.config_entries.async_unload(e.entry_id)


async def test_v1_without_address_fails_cleanly(hass):
    v1 = MockConfigEntry(domain=DOMAIN, version=1, title="Radiacode Analyse",
                         data={"spectrum_entity": "sensor.gibt_es_nicht", "source_entry_id": None}, options={})
    v1.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(v1.entry_id)
    assert v1.version == 1


async def test_config_flow_manual_and_bluetooth(hass):
    from unittest.mock import patch

    from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
    hass.config.language = "en"
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["type"] == FlowResultType.FORM and r["step_id"] == "user"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"address": "12:34", "live_window_min": 30,
                                                                       "analysis_interval_min": 10, "retention_days": 90})
    assert r["errors"] == {"address": "invalid_address"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"address": "aabbccddee01", "name": " ",
                                                                       "live_window_min": 45, "analysis_interval_min": 5,
                                                                       "retention_days": 30})
    assert r["type"] == FlowResultType.CREATE_ENTRY, r
    assert r["data"] == {"address": ADDR, "name": ADDR} and r["title"] == f"Radiacode Analysis – {ADDR}"
    assert r["options"]["live_window_min"] == 45 and r["options"]["poll_interval"] == 5
    assert r["options"]["spectrum_interval"] == 60 and r["options"]["acknowledged_writes"] is False
    await hass.async_block_till_done()
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"address": ADDR.lower(), "live_window_min": 30,
                                                                       "analysis_interval_min": 10, "retention_days": 90})
    assert r["type"] == FlowResultType.ABORT and r["reason"] == "already_configured"

    info = BluetoothServiceInfoBleak(name="RC-110-004013", address="aa:bb:cc:dd:ee:02", rssi=-60, manufacturer_data={},
                                     service_data={}, service_uuids=[], source="local", device=None, advertisement=None,
                                     connectable=True, time=0, tx_power=None)
    with patch("custom_components.radiacode_analysis.config_flow.async_discovered_service_info", return_value=[info]):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert r["type"] == FlowResultType.FORM
        schema = r["data_schema"].schema
        key = next(k for k in schema if k == "address")
        assert key.default() == "AA:BB:CC:DD:EE:02"
        assert schema[key].config["options"][0]["label"] == "Radiacode 110 (AA:BB:CC:DD:EE:02)"
        hass.config_entries.flow.async_abort(r["flow_id"])
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
    assert r["type"] == FlowResultType.FORM and r["step_id"] == "bluetooth_confirm"
    assert r["description_placeholders"] == {"name": "RC-110-004013"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"live_window_min": 30, "analysis_interval_min": 10,
                                                                       "retention_days": 90})
    assert r["type"] == FlowResultType.CREATE_ENTRY and r["data"] == {"address": "AA:BB:CC:DD:EE:02", "name": "Radiacode 110"}
    assert r["title"] == "Radiacode Analysis – Radiacode 110"
    await hass.async_block_till_done()
    for e in hass.config_entries.async_entries(DOMAIN):
        dev = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, e.data["address"]), e.entry_id)
        assert dev is not None
        assert dev.model == ("RC-110" if e.data["name"] == "Radiacode 110" else "Radiacode")
        await hass.config_entries.async_unload(e.entry_id)


def _settings(c, **kw):
    from custom_components.radiacode_analysis.device.radiacode_ble.protocol import RadiaCodeSettings
    return RadiaCodeSettings(**{"sound_on": True, "vibro_on": False, "display_on": True, "display_backlight_on": True,
                                "display_brightness": 5, "display_off_time": 1, "display_direction": 0,
                                "dr_alarm_level1": 40, "dr_alarm_level2": 120, "ds_alarm_level1": 100000,
                                "ds_alarm_level2": 200000, "cr_alarm_level1": 200, "cr_alarm_level2": 600, **kw})


async def test_device_entities_alarm_and_controls(hass, hass_ws_client):
    hass.config.language = "de"
    e = rc.entry(hass)
    counts = np.asarray(S["channels"], float)
    rc.push_state(hass, "x", attrs(counts, float(S["duration_s"]), time.time() - 300))
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    mgr = e.runtime_data
    c = mgr.coordinator
    reg = er.async_get(hass)

    def eid(domain, key):
        return reg.async_get_entity_id(domain, DOMAIN, f"{ADDR}-{key}")

    from unittest.mock import PropertyMock, patch
    with patch.object(type(c._client), "is_connected", new_callable=PropertyMock) as conn:
        conn.return_value = True
        from custom_components.radiacode_analysis.device.radiacode_ble.protocol import RadiaCodeData
        c._last_fresh_monotonic = time.monotonic()
        c._live_connection_since = time.monotonic()
        data = replace(c.data, sensors=RadiaCodeData(dose_rate=0.5, count_rate=25.0, accumulated_dose=1.0, battery=80,
                                                     temperature=21.0), settings=_settings(c))
        c._last_settings = data.settings
        c.async_set_updated_data(data)
        await hass.async_block_till_done()
        names = {k: hass.states.get(eid(d, k)).attributes["friendly_name"] for d, k in
                 (("sensor", "dose_rate"), ("sensor", "radiation_alarm"), ("switch", "sound_on"), ("number", "dr_alarm_level1"),
                  ("select", "display_direction"), ("button", "spectrum_reset"))}
        assert names == {"dose_rate": "Radiacode 110 Dosisleistung", "radiation_alarm": "Radiacode 110 Dosisleistungsalarm",
                         "sound_on": "Radiacode 110 Ton", "dr_alarm_level1": "Radiacode 110 Dosisleistungsalarm Stufe 1",
                         "display_direction": "Radiacode 110 Ausrichtung der Anzeige",
                         "spectrum_reset": "Radiacode 110 Spektrum zurücksetzen"}, names
        assert c.measurement_available
        assert hass.states.get(eid("sensor", "radiation_alarm")).state == "l1"
        al = [x for x in hass.states.async_all("binary_sensor")
              if x.attributes.get("friendly_name", "").endswith("Alarmschwelle erreicht")][0]
        assert al.state == "on" and al.attributes["level"] == 1, al
        assert al.attributes["alarms"][0]["kind"] == "dose_rate" and al.attributes["alarms"][0]["level"] == 1
        assert al.attributes["alarms"][0]["state"] == "l1"
        assert al.attributes["alarms"][0]["entity_id"] == eid("sensor", "radiation_alarm")
        assert hass.states.get(eid("select", "display_direction")).attributes["options"] == ["auto", "right", "left"]

        from custom_components.radiacode_analysis.device.button import RadiaCodeButton
        btn = next(x for x in hass.data["entity_components"]["button"].entities if isinstance(x, RadiaCodeButton)
                   and x.entity_description.key == "spectrum_reset")
        conn.return_value = False
        with pytest.raises(HomeAssistantError, match="Gerät ist nicht verbunden"):
            await btn.async_press()
        c.async_reset_spectrum = AsyncMock(side_effect=UpdateFailed("Device rejected the spectrum reset"))
        conn.return_value = True
        with pytest.raises(HomeAssistantError, match="Zurücksetzen nicht bestätigt"):
            await btn.async_press()
        c._user_disconnected = True
        with pytest.raises(HomeAssistantError, match="Verbindung ist ausgeschaltet"):
            await btn.async_press()
        c._user_disconnected = False

    rc.on_get_spectrum(lambda call: _resp(counts))
    res = await hass.services.async_call(DOMAIN, "get_spectrum", {}, blocking=True, return_response=True)
    assert res["channel_count"] == 1024 and res["calibration"]["a1"] == S["a1"]
    with pytest.raises(HomeAssistantError, match="Kein passendes Radiacode-Gerät"):
        await hass.services.async_call(DOMAIN, "get_spectrum", {"address": "00:00:00:00:00:00"}, blocking=True,
                                       return_response=True)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    m = await ws.receive_json()
    dev = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, ADDR), e.entry_id)
    assert m["result"]["device_id"] == dev.id and m["result"]["address"] == ADDR and m["result"]["connected"] is True
    own = [x for x in reg.entities.values() if x.platform == DOMAIN]
    assert {x.device_id for x in own} == {dev.id}
    await hass.config_entries.async_unload(e.entry_id)


async def _resp(counts):
    return {"duration_s": float(S["duration_s"]), "channel_count": 1024,
            "calibration": {"a0": S["a0"], "a1": S["a1"], "a2": S["a2"]}, "truncated": False,
            "channels": [int(x) for x in counts]}


async def test_truncated_and_serial_wait(hass):
    e = rc.entry(hass, serial="")
    e2_data = dict(e.data)
    e2_data.pop("serial")
    hass.config_entries.async_update_entry(e, data=e2_data)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    mgr = e.runtime_data
    c = mgr.coordinator
    from custom_components.radiacode_analysis.device.coordinator import RadiaCodeCoordinatorData
    from custom_components.radiacode_analysis.device.radiacode_ble.protocol import RadiaCodeData, RadiaCodeSettings, Spectrum
    sp = Spectrum(duration_s=600, a0=S["a0"], a1=S["a1"], a2=S["a2"], counts=list(synth.counts(synth.background_rate(), 600, 1).astype(int)))
    base = RadiaCodeCoordinatorData(sensors=RadiaCodeData(None, None, None, None, None), settings=RadiaCodeSettings())
    c.async_set_updated_data(replace(base, spectrum=sp))
    await hass.async_block_till_done()
    assert mgr.spectrum is None, "ohne Seriennummer wird noch nicht ausgewertet"
    c._serial_number = "RC-110-000777"
    c.async_set_updated_data(replace(base, spectrum=replace(sp, counts=list(sp.counts))))
    await hass.async_block_till_done()
    assert mgr.serial == "RC-110-000777" and mgr.data["serial"] == "RC-110-000777" and mgr.spectrum is not None
    short = replace(sp, counts=sp.counts[:500], truncated=True, duration_s=700)
    c.async_set_updated_data(replace(base, spectrum=short))
    await hass.async_block_till_done()
    assert mgr.spectrum["duration"] == 600
    await hass.config_entries.async_unload(e.entry_id)


async def test_take_over_without_old_device(hass):
    hass.config.language = "de"
    old, _dev, made = old_setup(hass, disabled=True, with_device=False)
    e = rc.entry(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    from custom_components.radiacode_analysis.migrate import async_take_over
    assert await async_take_over(hass, e) == 5
    await hass.config_entries.async_reload(e.entry_id)
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    dev = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, ADDR), e.entry_id)
    assert dev is not None and dev.manufacturer == "Radiacode" and dev.model == "RC-110"
    assert reg.async_get(made["dose_rate"]).device_id == dev.id
    assert hass.states.get(made["dose_rate"]) is not None
    assert hass.config_entries.async_get_entry(old.entry_id) is None
    await hass.config_entries.async_unload(e.entry_id)
    await hass.async_block_till_done()
