from dataclasses import replace
from datetime import UTC, datetime

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed
from hacompat import MockConfigEntry



def _p():
    from custom_components.radiacode_analysis.device.coordinator import RadiaCodeCoordinatorData
    from custom_components.radiacode_analysis.device.radiacode_ble import protocol
    return RadiaCodeCoordinatorData, protocol

DOMAIN = "radiacode_analysis"
ADDR = "AA:BB:CC:DD:EE:01"
OPTS = {"live_window_min": 30, "analysis_interval_min": 10, "retention_days": 90, "poll_interval": 5,
        "spectrum_interval": 60, "acknowledged_writes": False}
PENDING: dict = {}
GET: dict = {}


def entry(hass, options=None, address=ADDR, name="Radiacode 110", serial="RC-110-000000",
          title="Radiacode Analyse – Radiacode 110"):
    e = MockConfigEntry(domain=DOMAIN, version=2, unique_id=address, title=title,
                        data={"address": address, "name": name, "serial": serial}, options={**OPTS, **(options or {})})
    e.add_to_hass(hass)
    return e


def coordinator(hass, address=ADDR):
    return next((c for c in hass.data.get(DOMAIN, {}).values() if c.address == address), None)


def spectrum(attrs):
    return _p()[1].Spectrum(duration_s=attrs["duration_s"], a0=attrs["calibration_a0"], a1=attrs["calibration_a1"],
                    a2=attrs["calibration_a2"], counts=[int(x) for x in attrs["channels"]],
                    truncated=bool(attrs.get("truncated")))


def apply(c, sp, acquired):
    if not c._serial_number and not c.config_entry.data.get("serial"):
        c._serial_number = "RC-110-000000"
    c._last_spectrum_acquired_at = datetime.fromisoformat(acquired) if acquired else datetime.now(UTC)
    data_cls, pr = _p()
    data = c.data or data_cls(sensors=pr.RadiaCodeData(None, None, None, None, None), settings=pr.RadiaCodeSettings())
    c.async_set_updated_data(replace(data, spectrum=sp))


def push_state(hass, value, attrs, address=ADDR):
    if value in ("unavailable", "unknown") or not attrs or not attrs.get("channels"):
        return
    sp = spectrum(attrs)
    c = coordinator(hass, address)
    if c is None:
        PENDING[address] = (sp, attrs.get("acquired_at"))
        return
    apply(c, sp, attrs.get("acquired_at"))


def on_get_spectrum(func, address=ADDR):
    GET[address] = func


async def fake_get_spectrum(c, accumulated=False):
    func = GET.get(c.address)
    if func is None:
        raise UpdateFailed("Cannot read spectrum: device not connected")
    try:
        resp = await func(None)
    except HomeAssistantError as err:
        raise UpdateFailed(str(err)) from err
    cal = resp.get("calibration") or {}
    sp = _p()[1].Spectrum(duration_s=resp["duration_s"], a0=cal.get("a0"), a1=cal.get("a1"), a2=cal.get("a2"),
                  counts=list(resp["channels"]), truncated=bool(resp.get("truncated")))
    c._record_spectrum_success(sp)
    return sp


def start(c):
    pend = PENDING.pop(c.address, None)
    if pend:
        apply(c, *pend)
