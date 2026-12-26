from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import numpy as np

KIND = {"RC-103G": "GAGG"}


def poly_fit(energies) -> list[float]:
    e = np.asarray(energies, float)
    ch = np.arange(len(e), dtype=float)
    return [float(x) for x in np.polyfit(ch, e, 2)[::-1]]


def _dur(seconds: float) -> str:
    return f"PT{max(float(seconds), 0.0):.3f}S"


def _start(iso: str | None) -> str:
    if iso:
        try:
            return datetime.fromisoformat(iso).isoformat(timespec="seconds")
        except ValueError:
            pass
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_name(name: str) -> str:
    s = re.sub(r"[^\w\-. ]+", "_", name or "spectrum", flags=re.UNICODE).strip(" ._")
    return (s or "spectrum")[:80]


def to_n42(parts: list[dict], model: str | None, serial: str | None, energies) -> bytes:
    coeffs = " ".join(f"{c:.8g}" for c in poly_fit(energies))
    kind = KIND.get((model or "").upper(), "CsI")
    meas = []
    for i, p in enumerate(parts, 1):
        counts = " ".join(str(int(round(x))) for x in p["counts"])
        meas.append(
            f'  <RadMeasurement id="RadMeasurement-{i}">\n'
            f"    <Remark>{escape(p.get('name') or '')}</Remark>\n"
            f"    <MeasurementClassCode>{'Background' if p.get('background') else 'Foreground'}</MeasurementClassCode>\n"
            f"    <StartDateTime>{_start(p.get('start'))}</StartDateTime>\n"
            f"    <RealTimeDuration>{_dur(p['duration'])}</RealTimeDuration>\n"
            f'    <Spectrum id="Spectrum-{i}" radDetectorInformationReference="RadDetectorInformation-1" '
            f'energyCalibrationReference="EnergyCalibration-1">\n'
            f"      <LiveTimeDuration>{_dur(p['duration'])}</LiveTimeDuration>\n"
            f'      <ChannelData compressionCode="None">{counts}</ChannelData>\n'
            f"    </Spectrum>\n"
            f"  </RadMeasurement>\n")
    doc = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<RadInstrumentData xmlns="http://physics.nist.gov/N42/2011/N42" n42DocUUID="{uuid.uuid4()}">\n'
           f'  <RadInstrumentInformation id="RadInstrumentInformation-1">\n'
           f"    <RadInstrumentManufacturerName>Radiacode</RadInstrumentManufacturerName>\n"
           f"    <RadInstrumentIdentifier>{escape(serial or '')}</RadInstrumentIdentifier>\n"
           f"    <RadInstrumentModelName>{escape(model or 'Radiacode')}</RadInstrumentModelName>\n"
           f"    <RadInstrumentClassCode>Spectroscopic Personal Radiation Detector</RadInstrumentClassCode>\n"
           f"  </RadInstrumentInformation>\n"
           f'  <RadDetectorInformation id="RadDetectorInformation-1">\n'
           f"    <RadDetectorCategoryCode>Gamma</RadDetectorCategoryCode>\n"
           f"    <RadDetectorKindCode>{kind}</RadDetectorKindCode>\n"
           f"  </RadDetectorInformation>\n"
           f'  <EnergyCalibration id="EnergyCalibration-1">\n'
           f"    <CoefficientValues>{coeffs}</CoefficientValues>\n"
           f"  </EnergyCalibration>\n"
           + "".join(meas) + "</RadInstrumentData>\n")
    return doc.encode("utf-8")


def to_csv(part: dict, energies) -> bytes:
    lines = [f"# {part.get('name') or ''}".rstrip(), f"# duration_s={float(part['duration']):.1f}",
             "channel,counts,energy_keV"]
    for i, (c, e) in enumerate(zip(part["counts"], energies)):
        lines.append(f"{i},{int(round(c))},{float(e):.2f}")
    return ("\n".join(lines) + "\n").encode("utf-8")
