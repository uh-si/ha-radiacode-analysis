import gzip
import json
import re
from pathlib import Path

from custom_components.radiacode_analysis.nucdb import NuclideDB

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "radiacode_analysis"
FIELDS = {"summary", "occurs", "uses", "spectrum", "safety"}
CATS = {"natural", "medical", "fallout", "everyday", "industry"}
UNITS = {"sekunde": 1, "second": 1, "minute": 60, "stunde": 3600, "hour": 3600, "tag": 86400, "day": 86400,
         "woche": 604800, "week": 604800, "monat": 2629800, "month": 2629800, "jahr": 31557600, "year": 31557600}
SPECIAL = {511.0, 1022.0}
XR = [72.8, 75.0, 84.9, 87.3, 32.0, 36.4, 27.4, 31.0, 23.0, 5.9]
EL = {"Wasserstoff": "H", "Hydrogen": "H", "Kohlenstoff": "C", "Carbon": "C", "Kalium": "K", "Potassium": "K",
      "Cäsium": "Cs", "Caesium": "Cs", "Cesium": "Cs", "Bismut": "Bi", "Wismut": "Bi", "Bismuth": "Bi", "Blei": "Pb", "Lead": "Pb",
      "Thallium": "Tl", "Radium": "Ra", "Radon": "Rn", "Uran": "U", "Uranium": "U", "Thorium": "Th", "Actinium": "Ac",
      "Protactinium": "Pa", "Polonium": "Po", "Americium": "Am", "Plutonium": "Pu", "Neptunium": "Np", "Strontium": "Sr",
      "Yttrium": "Y", "Iod": "I", "Jod": "I", "Iodine": "I", "Cobalt": "Co", "Kobalt": "Co", "Barium": "Ba", "Europium": "Eu",
      "Technetium": "Tc", "Molybdän": "Mo", "Molybdenum": "Mo", "Fluor": "F", "Fluorine": "F", "Gallium": "Ga", "Germanium": "Ge",
      "Indium": "In", "Lutetium": "Lu", "Xenon": "Xe", "Krypton": "Kr", "Natrium": "Na", "Sodium": "Na", "Zirconium": "Zr",
      "Zirkonium": "Zr", "Niob": "Nb", "Niobium": "Nb", "Ruthenium": "Ru", "Rhodium": "Rh", "Cer": "Ce", "Cerium": "Ce",
      "Praseodym": "Pr", "Praseodymium": "Pr", "Antimon": "Sb", "Antimony": "Sb", "Tellur": "Te", "Tellurium": "Te",
      "Lanthan": "La", "Lanthanum": "La", "Silber": "Ag", "Silver": "Ag", "Mangan": "Mn", "Manganese": "Mn", "Eisen": "Fe",
      "Iron": "Fe", "Zink": "Zn", "Zinc": "Zn", "Selen": "Se", "Selenium": "Se", "Iridium": "Ir", "Ytterbium": "Yb",
      "Thulium": "Tm", "Samarium": "Sm", "Promethium": "Pm", "Nickel": "Ni", "Beryllium": "Be", "Stickstoff": "N",
      "Nitrogen": "N", "Sauerstoff": "O", "Oxygen": "O", "Chrom": "Cr", "Chromium": "Cr", "Thallium": "Tl", "Rubidium": "Rb",
      "Holmium": "Ho", "Erbium": "Er", "Gadolinium": "Gd", "Terbium": "Tb", "Dysprosium": "Dy", "Hafnium": "Hf", "Tantal": "Ta",
      "Tantalum": "Ta", "Wolfram": "W", "Tungsten": "W", "Gold": "Au", "Quecksilber": "Hg", "Mercury": "Hg", "Calcium": "Ca",
      "Scandium": "Sc", "Chlor": "Cl", "Chlorine": "Cl", "Argon": "Ar", "Phosphor": "P", "Phosphorus": "P", "Schwefel": "S",
      "Sulfur": "S", "Californium": "Cf", "Curium": "Cm", "Francium": "Fr", "Astat": "At", "Astatine": "At", "Kupfer": "Cu",
      "Copper": "Cu", "Cadmium": "Cd", "Zinn": "Sn", "Tin": "Sn", "Rhenium": "Re", "Osmium": "Os", "Platin": "Pt", "Platinum": "Pt"}


def _num(s, lang):
    return float(s.replace(".", "").replace(",", ".") if lang == "de" else s.replace(",", ""))


def _entries():
    with gzip.open(ROOT / "wiki.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)["entries"]


def test_wiki_structure():
    db = NuclideDB()
    E = _entries()
    assert len(E) >= 90
    lib = {v.get("parent") for v in db.library.values() if v.get("parent")}
    assert lib <= set(E), lib - set(E)
    for sym, w in E.items():
        assert sym in db.nuclides, sym
        assert w["cat"] in CATS, sym
        assert set(w["title"]) == {"de", "en"}, sym
        for lang in ("de", "en"):
            assert set(w[lang]) == FIELDS, (sym, lang)
            for k, txt in w[lang].items():
                assert len(txt) >= (15 if k == "uses" else 40) and not re.search(r"[*#`<>]", txt), (sym, lang, k)
        assert 1 <= len(w["refs"]) <= 6 and all(r[1].startswith("https://") for r in w["refs"]), sym


def _mentioned(db, text):
    out = set()
    for el, a, m in re.findall(r"\b([A-Z][a-z]?)-(\d{1,3})(m?)\b", text):
        if f"{el}{a}{m}" in db.nuclides:
            out.add(f"{el}{a}{m}")
    for name, a, m in re.findall(r"\b([A-ZÄÖÜa-zäöü][a-zäöü]+)-(\d{1,3})(m?)\b", text):
        name = name[0].upper() + name[1:]
        if name in EL and f"{EL[name]}{a}{m}" in db.nuclides:
            out.add(f"{EL[name]}{a}{m}")
    return out


def _lines(db, sym):
    d = dict(db.own_lines(sym))
    d.update(db.chain_lines(sym))
    return {e for e, i in d.items() if i >= 1e-4}


def _hls(db, sym):
    h = {db.half_life(sym)} | {db.half_life(c) for c, _b, _m in db.transitions.get(sym, []) if c}
    return {x for x in h if x and x != float("inf")}


def test_wiki_numbers_match_named_nuclides():
    db = NuclideDB()
    bad = []
    for sym, w in _entries().items():
        for lang in ("de", "en"):
            for k, txt in w[lang].items():
                prev = ""
                for sent in re.split(r"(?<!bzw\.)(?<!ca\.)(?<=[.;!?])\s+(?=[A-ZÄÖÜ0-9„“\"(])", txt):
                    names = _mentioned(db, sent) | _mentioned(db, prev) | {sym}
                    prev = sent
                    pool = set(XR) if re.search(r"Röntgen|X-ray", sent) else set()
                    if re.search(r"Messgrenze|measuring limit|unter 20|below 20", sent):
                        pool.add(20.0)
                    if re.search(r"Compton|Rückstreu|backscatter", sent):
                        pool |= {477.0, 184.0}
                    hpool = set()
                    for n in names:
                        pool |= _lines(db, n)
                        hpool |= _hls(db, n)
                    for m in re.finditer(r"((?:\d[\d.,]*\s*(?:,|und|and|bis|to|–|-|oder|or|sowie|as well as|/)\s*)*\d[\d.,]*)\s*keV", sent):
                        for n in re.findall(r"\d[\d.,]*\d|\d", m.group(1)):
                            x = _num(n, lang)
                            if x not in SPECIAL and not any(abs(x - e) <= max(1.5, 0.004 * e) for e in pool):
                                bad.append((sym, lang, k, n))
                    for m in re.finditer(r"(?:Halbwertszeit|half-life)(?:(?!nach|after)[^.;:]){0,25}?(\d[\d.,]*)\s*(Milliarden|Millionen|billion|million)?\s*([A-Za-zä]+)", sent):
                        u = next((s for p, s in UNITS.items() if m.group(3).lower().startswith(p)), None)
                        if not u:
                            continue
                        sec = _num(m.group(1), lang) * u * {"Milliarden": 1e9, "billion": 1e9, "Millionen": 1e6, "million": 1e6}.get(m.group(2) or "", 1)
                        if not any(abs(sec / h - 1) < 0.06 for h in hpool):
                            bad.append((sym, lang, k, m.group(0)))
    assert not bad, bad


def test_wiki_list_and_detail():
    db = NuclideDB()
    lst = db.wiki_list()
    assert len(lst) == len(_entries())
    cs = next(x for x in lst if x["symbol"] == "Cs137")
    assert cs["title"] == {"de": "Cäsium-137", "en": "Caesium-137"} and 661.7 in cs["lines"]
    assert all(x["lines"] == [] or all(e >= 30 for e in x["lines"]) for x in lst)
    d = db.detail("Tc99m")
    assert d["wiki"]["cat"] == "medical" and "140" in d["wiki"]["de"]["summary"]
    assert db.detail("Xe999") is None
    assert db.detail("U239")["wiki"] is None
    keys = {x["symbol"]: x["lines"] for x in lst}
    assert keys["U238"][:2] == [63.3, 92.4] and not any(abs(e - 609.3) < 1 for e in keys["U238"])
    assert keys["U234"] == [] and keys["Th230"] == []
    assert keys["Ra226"][0] == 609.3 and keys["Th232"][:2] == [238.6, 2614.5]
    cs = db.detail("Cs137")
    assert cs["practical_lines"][0]["energy"] == 661.66 and cs["practical_lines"][0]["intensity"] > 0.8
    assert db.detail("Am241")["practical_lines"] == []
    assert not any(abs(x["energy"] - 609.3) < 1 for x in db.detail("U238")["practical_lines"])
