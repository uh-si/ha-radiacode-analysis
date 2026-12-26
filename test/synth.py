import os
import sys
from math import erf

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "custom_components"))

from radiacode_analysis.analysis import Analyzer
from radiacode_analysis.nucdb import NuclideDB

CAL = (3.2, 2.41, 0.00031)
GAIN = 1.012
DB = NuclideDB()
AN = Analyzer(DB, "RC-110")
CH = np.arange(1024, dtype=float)
E_DEV = CAL[0] + CAL[1] * CH + CAL[2] * CH * CH
E = E_DEV * GAIN
DE = np.gradient(E)
_ERF = np.vectorize(erf)


def shape(key: str) -> np.ndarray:
    m = np.zeros_like(E)
    for e, i in DB.library_lines(key).items():
        if e < 40 or i < 1e-4:
            continue
        s = float(AN.fwhm(e)) / 2.355
        w = i * AN.eff(e)
        m += w * np.exp(-(E - e) ** 2 / (2 * s * s)) * DE / (s * 2.5066)
        k = 2 * e / 511.0
        ec, eb = e * k / (1 + k), e / (1 + k)
        if e > 100:
            sc = float(AN.fwhm(ec)) / 2.355
            m += w * 0.8 * (e / 300.0) ** 0.8 * 0.5 * (1 - _ERF((E - ec) / (sc * 1.414))) / ec * DE
            sb = 1.5 * float(AN.fwhm(eb)) / 2.355
            m += w * 0.04 * np.exp(-(E - eb) ** 2 / (2 * sb * sb)) * DE / (sb * 2.5066)
    return m / m.sum()


def continuum() -> np.ndarray:
    roll = 1.0 / (1.0 + np.exp(-(E - 28.0) / 4.0))
    c = (np.exp(-E / 95.0) + 0.22 * np.exp(-E / 420.0) + 0.004 * np.exp(-E / 1800.0)) * roll * DE
    return c / c.sum()


def background_rate() -> np.ndarray:
    return (continuum() * 14.0 + shape("K-40") * 0.9 + shape("U-238-Reihe") * 1.6
            + shape("Th-232-Reihe") * 1.1)


def sample_rate(key: str, cps: float) -> np.ndarray:
    return shape(key) * cps


def counts(rate: np.ndarray, seconds: float, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).poisson(rate * seconds).astype(float)


def background(seconds: float = 30 * 86400, seed: int = 1) -> dict:
    return {"channels": counts(background_rate(), seconds, seed).astype(int).tolist(), "duration_s": seconds,
            "a0": CAL[0], "a1": CAL[1], "a2": CAL[2]}


def radiacode_xml(name: str, c, seconds: float, serial: str = "RC-110-000000") -> bytes:
    pts = "".join(f"<DataPoint>{int(x)}</DataPoint>" for x in c)
    coef = "".join(f"<Coefficient>{v}</Coefficient>" for v in CAL)
    return (f'<?xml version="1.0"?><ResultDataFile><FormatVersion>120920</FormatVersion><ResultDataList><ResultData>'
            f"<DeviceConfigReference><Name>Radiacode 110</Name></DeviceConfigReference>"
            f"<StartTime>2026-12-20T10:00:00</StartTime><EnergySpectrum><NumberOfChannels>{len(c)}</NumberOfChannels>"
            f"<SpectrumName>{name}</SpectrumName><SerialNumber>{serial}</SerialNumber>"
            f"<EnergyCalibration><PolynomialOrder>2</PolynomialOrder><Coefficients>{coef}</Coefficients>"
            f"</EnergyCalibration><MeasurementTime>{int(seconds)}</MeasurementTime>"
            f"<Spectrum>{pts}</Spectrum></EnergySpectrum></ResultData></ResultDataList></ResultDataFile>").encode()


def track_text(name: str = "Test", n: int = 60) -> bytes:
    rows = ["Track: " + name + "\tRC-110-000000\t\tEC",
            "Timestamp\tTime\tLatitude\tLongitude\tAccuracy\tDoseRate\tCountRate\tComment"]
    t0 = 134422488000000000
    for i in range(n):
        a = 2 * np.pi * i / n
        dose = 10.0 + (8.0 if i == n // 3 else 0.0) + np.sin(a)
        rows.append(f"{t0 + i * 100000000}\t2026-12-20 14:00:{i % 60:02d}\t{50.0 + 0.002 * np.sin(a):.7f}\t"
                    f"{8.0 + 0.003 * np.cos(a):.7f}\t5.0\t{dose:.2f}\t{dose * 0.72:.2f}\t ")
    return ("\n".join(rows) + "\n").encode()
