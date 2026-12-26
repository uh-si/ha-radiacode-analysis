import sys

import numpy as np

try:
    import homeassistant
except ImportError:
    homeassistant = None

import synth
from radiacode_analysis.analysis import Spectrum
from radiacode_analysis.i18n import pick
from radiacode_analysis.importers import parse_file
from radiacode_analysis.processing import analyze_import

FAILS = []


def check(cond, text):
    print(("ok    " if cond else "FEHLER") + "  " + text)
    if not cond:
        FAILS.append(text)


BG = synth.background()
BGS = Spectrum.from_lists(BG["channels"], BG["duration_s"], *synth.CAL)
R = synth.AN.analyze(BGS)
GAIN, LOW = R.gain, R.low
keys = {n["key"] for n in R.nuclides}
check(keys == {"K-40", "U-238-Reihe", "Th-232-Reihe"}, f"Hintergrund: natürliche Reihen erkannt ({sorted(keys)})")
check(abs(GAIN - synth.GAIN) < 0.01, f"Energiekorrektur gelernt ({GAIN:.4f} statt {synth.GAIN})")
check(pick(R.summary, "de") == "Natürlicher Untergrund" and pick(R.summary, "en") == "Natural background",
      "Zusammenfassung zweisprachig")
RATE = synth.background_rate()


def sample(key, cps, seconds, seed):
    rate = RATE + (synth.sample_rate(key, cps) if key else 0)
    return Spectrum.from_lists(synth.counts(rate, seconds, seed).tolist(), seconds, *synth.CAL)


for seed in range(5):
    r = synth.AN.analyze_difference(sample(None, 0, 3600, 100 + seed), BGS, gain=GAIN, low=LOW)
    check(not r.nuclides, f"Leerprobe {seed + 1}: nichts über dem Hintergrund ({[n['key'] for n in r.nuclides]})")

for key, cps, secs in (("Cs-137", 1.5, 3600), ("Am-241", 2.0, 1800), ("Co-60", 1.5, 3600), ("Th-232-Reihe", 3.0, 3600),
                       ("Ra-226", 3.0, 3600), ("I-131", 2.0, 3600), ("Eu-152", 2.0, 3600)):
    r = synth.AN.analyze_difference(sample(key, cps, secs, 7), BGS, gain=GAIN, low=LOW)
    top = [n for n in r.nuclides if n["level"] == "sicher"]
    alts = {a.get("de") if isinstance(a, dict) else a for n in r.nuclides for a in n.get("also", [])}
    found = key in {n["key"] for n in top} or synth.DB.library[key]["name"] in alts
    check(found, f"Probe {key} ({cps} cps, {secs // 60} min) erkannt ({[n['key'] for n in r.nuclides]})")
    others = [n["key"] for n in top if n["key"] != key and synth.DB.library[n["key"]]["group"] != "natürlich"]
    check(not others, f"Probe {key}: keine falschen künstlichen Nuklide ({others})")

ATT = 0.9 * np.exp(-0.4 * (100.0 / np.maximum(synth.E, 30)) ** 1.2)
for seed in range(5):
    c = synth.counts(RATE * ATT, 3600, 200 + seed)
    r = synth.AN.analyze_difference(Spectrum.from_lists(c.tolist(), 3600, *synth.CAL), BGS, gain=GAIN, low=LOW)
    check(not r.nuclides, f"Abschirmende Leerprobe {seed + 1}: nichts gemeldet ({[n['key'] for n in r.nuclides]})")
c = synth.counts(RATE * ATT + synth.sample_rate("Cs-137", 1.0), 3600, 300)
r = synth.AN.analyze_difference(Spectrum.from_lists(c.tolist(), 3600, *synth.CAL), BGS, gain=GAIN, low=LOW)
check([n["key"] for n in r.nuclides] == ["Cs-137"], f"Abschirmende Probe mit Cs-137 erkannt ({[n['key'] for n in r.nuclides]})")
check(any("ambient" in pick(x, "en") for x in r.notes), "Abschirmung als Hinweis genannt")

cs = synth.counts(RATE + synth.sample_rate("Cs-137", 2.0), 7200, 11)
items = parse_file("probe.xml", synth.radiacode_xml("Probe", cs, 7200))
check(len(items) == 1 and items[0]["type"] == "spectrum" and items[0]["duration"] == 7200, "XML-Import gelesen")
cal = {"serial": "RC-110-000000", "model": "RC-110", "a0": synth.CAL[0], "a1": synth.CAL[1], "a2": synth.CAL[2],
       "gain": GAIN, "low": LOW}
res = analyze_import(synth.DB, "probe.xml", synth.radiacode_xml("Probe", cs, 7200), {}, cal)
names = [n["key"] for it in res["items"] for n in (it.get("result") or {}).get("nuclides", [])]
check("Cs-137" in names, f"Import ausgewertet: Cs-137 gefunden ({names})")
tr = parse_file("test.rctrk", synth.track_text())
check(tr[0]["type"] == "track" and len(tr[0]["points"]) == 60, "Strecke gelesen")
check(abs(max(p["dose"] for p in tr[0]["points"]) - 0.18) < 0.02, "Strecke: µR/h in µSv/h umgerechnet")

print()
if FAILS:
    print(f"{len(FAILS)} Fehler")
    sys.exit(1)
print("Alle Analyse-Prüfungen bestanden")
