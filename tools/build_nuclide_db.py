import gzip
import json
import sys
import xml.etree.ElementTree as ET

MIN_LINE = 1e-5
DROP = {"Pa234m": [43.5]}


def sig(v, n=5):
    return float(f"{v:.{n}g}")


def num(v):
    if v is None or v == "":
        return None
    if v.upper() == "INF":
        return -1
    return float(v)


def build(src):
    nuclides, transitions, lines, pos = {}, {}, {}, {}
    for _, el in ET.iterparse(src, events=("end",)):
        tag = el.tag.split("}")[-1]
        if tag == "nuclide":
            hl = num(el.get("halfLife"))
            nuclides[el.get("symbol")] = [int(el.get("atomicNumber")), int(el.get("massNumber")),
                                         int(el.get("isomerNumber") or 0), hl]
        elif tag == "transition":
            parent = el.get("parent")
            br = float(el.get("branchRatio") or 0)
            child = el.get("child") or None
            tr = transitions.setdefault(parent, [])
            if child is None or br > 0:
                tr.append([child, round(br, 6), el.get("mode")])
            acc = lines.setdefault(parent, {})
            for p in el:
                kind = p.tag.split("}")[-1]
                if kind in ("gamma", "xray"):
                    w = br * float(p.get("intensity") or 0)
                    if w >= MIN_LINE:
                        e = round(float(p.get("energy")), 2)
                        acc[e] = acc.get(e, 0.0) + w
                elif kind == "positron":
                    y = br * float(p.get("intensity") or 0)
                    if y > 0:
                        pos[parent] = pos.get(parent, 0.0) + y
            el.clear()
    for k, es in DROP.items():
        for e in es:
            lines.get(k, {}).pop(e, None)
    lines = {k: [[e, sig(i)] for e, i in sorted(v.items())] for k, v in lines.items() if v}
    return {"source": "SandiaDecay (Sandia National Laboratories), derived from ENSDF", "nuclides": nuclides,
            "transitions": transitions, "lines": lines,
            "annihilation": {k: round(2 * v, 6) for k, v in pos.items() if k in nuclides}}


if __name__ == "__main__":
    db = build(sys.argv[1])
    with gzip.open(sys.argv[2], "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(db, f, separators=(",", ":"))
    print(len(db["nuclides"]), "Nuklide,", sum(len(v) for v in db["lines"].values()), "Linien")
