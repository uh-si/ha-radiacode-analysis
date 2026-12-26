import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INT = os.path.join(ROOT, "custom_components", "radiacode_analysis")
sys.path.insert(0, os.path.join(ROOT, "custom_components"))
try:
    import homeassistant
except ImportError:
    homeassistant = None
from radiacode_analysis.i18n import CATALOG

PH = re.compile(r"\{(\w+)[^}]*\}")
UML = re.compile(r"[äöüÄÖÜß„]")
FAILS = []


def fail(text):
    FAILS.append(text)
    print("FEHLER  " + text)


def de_quotes(where, text):
    if text.count("„") != text.count("“") or "”" in text:
        fail(f"{where}: deutsche Anführungszeichen falsch in {text!r}")


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[prefix + k] = v
    return out


def load(name):
    return json.load(open(os.path.join(INT, name), encoding="utf-8"))


de, en, strings = flat(load("translations/de.json")), flat(load("translations/en.json")), flat(load("strings.json"))
de.pop("title", None)
if set(de) != set(en):
    fail(f"translations: nur de {sorted(set(de) - set(en))}, nur en {sorted(set(en) - set(de))}")
for k in de.keys() & en.keys():
    if set(PH.findall(de[k])) != set(PH.findall(en[k])):
        fail(f"translations {k}: Platzhalter unterschiedlich")
    if UML.search(en[k]):
        fail(f"translations en {k}: deutsche Zeichen in {en[k]!r}")
    de_quotes(f"translations de {k}", de[k])
ref = re.compile(r"\[%key:component::radiacode_analysis::(.+)%\]")
for k, v in strings.items():
    m = ref.fullmatch(v)
    v2 = flat(load("strings.json")).get(m.group(1).replace("::", ".")) if m else v
    if en.get(k) != v2:
        fail(f"strings.json {k} weicht von en.json ab")
if set(strings) != set(en):
    fail("strings.json und en.json haben unterschiedliche Schlüssel")

n = 0
for k, v in CATALOG.items():
    if set(v) != {"de", "en"}:
        fail(f"Katalog {k}: Sprachen {sorted(v)}")
        continue
    a, b = v["de"], v["en"]
    if isinstance(a, tuple) != isinstance(b, tuple) or (isinstance(a, tuple) and len(a) != len(b)):
        fail(f"Katalog {k}: Pluralformen unterschiedlich")
        continue
    for x, y in zip(a if isinstance(a, tuple) else (a,), b if isinstance(b, tuple) else (b,)):
        n += 1
        if set(PH.findall(x)) != set(PH.findall(y)):
            fail(f"Katalog {k}: Platzhalter {PH.findall(x)} / {PH.findall(y)}")
        if UML.search(y):
            fail(f"Katalog en {k}: deutsche Zeichen in {y!r}")
        de_quotes(f"Katalog de {k}", x)

lib = load("library.json")
for k, v in lib.items():
    for f in ("name", "name_en", "src", "src_en", "short", "short_en"):
        if not str(v.get(f, "")).strip():
            fail(f"library {k}: {f} fehlt")
    for f in ("name_en", "src_en"):
        if UML.search(str(v.get(f, ""))):
            fail(f"library {k}: deutsche Zeichen in {f}")

card = open(os.path.join(INT, "frontend", "radiacode-analyse-card.js"), encoding="utf-8").read()
node = shutil.which("node")
if node:
    start = card.index("const I18N = {") + len("const I18N = ")
    depth, i, q = 0, start, None
    while True:
        c = card[i]
        if q:
            if c == "\\":
                i += 1
            elif c == q:
                q = None
        elif c in "\"'`":
            q = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    obj = json.loads(subprocess.run([node, "-e", "process.stdout.write(JSON.stringify(eval('(' + require('fs')"
                                     ".readFileSync(0, 'utf8') + ')')))"], input=card[start:i + 1],
                                    capture_output=True, text=True, check=True).stdout)
    kd, ke = set(obj["de"]), set(obj["en"])
    if kd != ke:
        fail(f"Karte: nur de {sorted(kd - ke)}, nur en {sorted(ke - kd)}")
    for k in kd & ke:
        n += 1
        if set(PH.findall(obj["de"][k])) != set(PH.findall(obj["en"][k])):
            fail(f"Karte {k}: Platzhalter unterschiedlich")
        if UML.search(obj["en"][k]):
            fail(f"Karte en {k}: deutsche Zeichen in {obj['en'][k]!r}")
        de_quotes(f"Karte de {k}", obj["de"][k])
else:
    print("Hinweis: node fehlt, Kartentexte nicht geprüft")

if FAILS:
    print(f"{len(FAILS)} Fehler")
    sys.exit(1)
print(f"{n} Textpaare Deutsch/Englisch geprüft, alles vollständig")
