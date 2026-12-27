from __future__ import annotations

import math
import zlib
from datetime import datetime

from .i18n import T, pick

HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584, 556, 556, 556, 222, 556, 333, 1000, 556, 556, 333, 1000, 667, 333, 1000, 556, 611, 556, 556, 222, 222, 333, 333, 350, 556, 1000, 333, 1000, 500, 333, 944, 556, 500, 667, 278, 333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333, 737, 333, 400, 584, 333, 333, 333, 556, 537, 278, 333, 333, 365, 556, 834, 834, 834, 611, 667, 667, 667, 667, 667, 667, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722, 722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556, 889, 500, 556, 556, 556, 556, 278, 278, 278, 278, 556, 556, 556, 556, 556, 556, 556, 584, 611, 556, 556, 556, 556, 500, 556, 500]
HELV_B = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584, 556, 556, 556, 278, 556, 500, 1000, 556, 556, 333, 1000, 667, 333, 1000, 556, 611, 556, 556, 278, 278, 500, 500, 350, 556, 1000, 333, 1000, 556, 333, 944, 556, 500, 667, 278, 333, 556, 556, 556, 556, 280, 556, 333, 737, 370, 556, 584, 333, 737, 333, 400, 584, 333, 333, 333, 611, 556, 278, 333, 333, 365, 556, 834, 834, 834, 611, 722, 722, 722, 722, 722, 722, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278, 722, 722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556, 889, 556, 556, 556, 556, 556, 278, 278, 278, 278, 611, 611, 611, 611, 611, 611, 611, 584, 611, 611, 611, 611, 611, 556, 611, 556]

REPL = {"σ": "sigma", "≥": ">=", "≤": "<=", "→": "->", "☢": "", "ε": "e", "⁻": "-", "⁺": "+", "β": "beta", "≈": "~",
        "\u2009": " ", "\u202f": " "}
GREEN = (0.09, 0.64, 0.29)
GREY = (0.39, 0.45, 0.55)
DARK = (0.06, 0.09, 0.16)
LIGHT = (0.95, 0.96, 0.97)
RED = (0.86, 0.15, 0.15)
AMBER = (0.85, 0.55, 0.05)


def _enc(s: str) -> bytes:
    s = "".join(REPL.get(ch, ch) for ch in str(s))
    return s.encode("cp1252", errors="replace")


class Pdf:
    W, H = 595.28, 841.89

    def __init__(self) -> None:
        self.pages: list[list[str]] = []
        self.new_page()

    def new_page(self) -> None:
        self.cur: list[str] = []
        self.pages.append(self.cur)

    @staticmethod
    def width(s: str, size: float, bold: bool = False) -> float:
        tab = HELV_B if bold else HELV
        return sum(tab[b - 32] if 32 <= b < 256 else 556 for b in _enc(s)) * size / 1000.0

    def text(self, x: float, y: float, s: str, size: float = 9, bold: bool = False, color=DARK,
             align: str = "left") -> None:
        if align == "right":
            x -= self.width(s, size, bold)
        elif align == "center":
            x -= self.width(s, size, bold) / 2
        raw = _enc(s).replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        self.cur.append(f"BT {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg /{'F2' if bold else 'F1'} {size:.2f} Tf "
                        f"{x:.2f} {self.H - y:.2f} Td (")
        self.cur.append(raw.decode("latin-1"))
        self.cur.append(") Tj ET\n")

    def line(self, x1: float, y1: float, x2: float, y2: float, w: float = 0.5, color=GREY, dash: str = "") -> None:
        self.cur.append(f"q {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {w:.2f} w [{dash}] 0 d "
                        f"{x1:.2f} {self.H - y1:.2f} m {x2:.2f} {self.H - y2:.2f} l S Q\n")

    def rect(self, x: float, y: float, w: float, h: float, fill=None, stroke=None, lw: float = 0.5) -> None:
        ops = []
        if fill:
            ops.append(f"{fill[0]:.3f} {fill[1]:.3f} {fill[2]:.3f} rg")
        if stroke:
            ops.append(f"{stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG {lw:.2f} w")
        op = "B" if fill and stroke else "f" if fill else "S"
        self.cur.append(f"q {' '.join(ops)} {x:.2f} {self.H - y - h:.2f} {w:.2f} {h:.2f} re {op} Q\n")

    def poly(self, pts, w: float = 0.8, color=GREEN) -> None:
        if len(pts) < 2:
            return
        body = " ".join(f"{x:.2f} {self.H - y:.2f} {'m' if i == 0 else 'l'}" for i, (x, y) in enumerate(pts))
        self.cur.append(f"q {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {w:.2f} w 1 j {body} S Q\n")

    def wrap(self, s: str, size: float, maxw: float, bold: bool = False) -> list[str]:
        out, line = [], ""
        for word in str(s).split():
            cand = f"{line} {word}".strip()
            if self.width(cand, size, bold) <= maxw or not line:
                line = cand
            else:
                out.append(line)
                line = word
        if line:
            out.append(line)
        return out or [""]

    def build(self) -> bytes:
        objs: list[bytes] = []
        n_pages = len(self.pages)
        objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(n_pages))
        objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
        objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        for i, page in enumerate(self.pages):
            data = zlib.compress("".join(page).encode("latin-1"))
            objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.W} {self.H}] "
                        f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {6 + 2 * i} 0 R >>".encode())
            objs.append(f"<< /Length {len(data)} /Filter /FlateDecode >>\nstream\n".encode() + data + b"\nendstream")
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offs = []
        for k, body in enumerate(objs, 1):
            offs.append(len(out))
            out += f"{k} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        for o in offs:
            out += f"{o:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


def _n(v: float, spec: str, lang: str) -> str:
    from .i18n import _Fmt
    return _Fmt(lang).format_field(float(v), spec)


def _dt(iso: str | None, lang: str) -> str:
    if not iso:
        return "–"
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    return d.strftime("%d.%m.%Y, %H:%M") if lang == "de" else d.strftime("%m/%d/%Y, %I:%M %p")


def _hms(s: float) -> str:
    s = int(round(float(s or 0)))
    h, m, x = s // 3600, (s % 3600) // 60, s % 60
    return f"{h} h {m:02d} min" if h else f"{m} min {x:02d} s" if m else f"{x} s"


def _hl(sec: float, lang: str) -> str:
    if sec < 2 * 86400:
        return f"{_n(sec / 3600, ',.1f', lang)} h"
    return f"{_n(sec / 86400, ',.1f', lang)} d"


def _tx(v, lang: str) -> str:
    return pick(v, lang) if isinstance(v, (dict, list)) else str(v or "")


class _Layout:
    def __init__(self, pdf: Pdf, lang: str, footer: str) -> None:
        self.pdf, self.lang, self.footer = pdf, lang, footer
        self.y = 48.0
        self.left, self.right = 48.0, Pdf.W - 48.0

    def need(self, h: float) -> None:
        if self.y + h > Pdf.H - 60:
            self.pdf.new_page()
            self.y = 48.0

    def heading(self, s: str) -> None:
        self.need(40)
        self.y += 10
        self.pdf.text(self.left, self.y + 11, s, 12, True, GREEN)
        self.y += 20

    def para(self, s: str, size: float = 9, color=DARK, bold: bool = False) -> None:
        for ln in self.pdf.wrap(s, size, self.right - self.left, bold):
            self.need(size * 1.45)
            self.pdf.text(self.left, self.y + size, ln, size, bold, color)
            self.y += size * 1.45

    def table(self, cols: list[tuple[str, float, str]], rows: list[list[str]], size: float = 8.5) -> None:
        total = self.right - self.left
        widths = [c[1] * total for c in cols]

        def draw_row(cells, bold, fill):
            wrapped = [self.pdf.wrap(c, size, w - 8, bold) for c, w in zip(cells, widths)]
            h = max(len(x) for x in wrapped) * size * 1.35 + 6
            self.need(h)
            if fill:
                self.pdf.rect(self.left, self.y, total, h, fill=fill)
            x = self.left
            for lines, w, (_, _, al) in zip(wrapped, widths, cols):
                for k, ln in enumerate(lines):
                    yy = self.y + 4 + size + k * size * 1.35
                    if al == "right":
                        self.pdf.text(x + w - 4, yy, ln, size, bold, align="right")
                    else:
                        self.pdf.text(x + 4, yy, ln, size, bold)
                x += w
            self.y += h
            self.pdf.line(self.left, self.y, self.right, self.y, 0.3, (0.85, 0.87, 0.9))

        draw_row([c[0] for c in cols], True, LIGHT)
        for r in rows:
            draw_row(r, False, None)
        self.y += 4

    def chart(self, energies, series, ylabel: str, caption: str) -> None:
        h = 190.0
        self.need(h + 40)
        x0, x1 = 20.0, 3000.0
        L, T, W, H = self.left + 34, self.y + 6, self.right - self.left - 40, h - 30
        e = [float(v) for v in energies]
        vals = [v for _, ys, _ in series for v, ee in zip(ys, e) if x0 <= ee <= x1 and v > 0]
        if not vals:
            return
        ymax = max(vals) * 1.6
        lo = max(min(vals), ymax * 1e-5)
        lo = 10 ** math.floor(math.log10(lo))

        def Y(v):
            v = max(v, lo)
            return T + H - (math.log10(v) - math.log10(lo)) / (math.log10(ymax) - math.log10(lo)) * H

        def X(v):
            return L + (v - x0) / (x1 - x0) * W

        self.pdf.rect(L, T, W, H, stroke=(0.8, 0.82, 0.85), lw=0.5)
        for ev in range(500, 3001, 500):
            self.pdf.line(X(ev), T, X(ev), T + H, 0.3, (0.88, 0.9, 0.92))
            self.pdf.text(X(ev), T + H + 10, _n(ev, ",.0f", self.lang), 7, color=GREY, align="center")
        self.pdf.text(L + W, T + H + 20, "keV", 7, color=GREY, align="right")
        p = math.floor(math.log10(lo))
        while 10 ** p <= ymax:
            if 10 ** p >= lo:
                yy = Y(10 ** p)
                self.pdf.line(L, yy, L + W, yy, 0.3, (0.88, 0.9, 0.92))
                lbl = _n(10 ** p, ",.0f", self.lang) if p >= 0 else f"{10 ** p:g}"
                self.pdf.text(L - 3, yy + 2.5, lbl, 7, color=GREY, align="right")
            p += 1
        self.pdf.text(self.left, T - 2, ylabel, 7, color=GREY)
        for _, ys, color in series:
            pts = [(X(ee), Y(v)) for ee, v in zip(e, ys) if x0 <= ee <= x1]
            self.pdf.poly(pts, 0.7, color)
        self.y = T + H + 26
        self.para(caption, 8, GREY)


def build_report(ctx: dict, lang: str) -> bytes:
    pdf = Pdf()
    footer = pick(T("rep.footer", v=ctx["version"], date=_dt(ctx["created"], lang)), lang)
    lay = _Layout(pdf, lang, footer)
    pdf.rect(0, 0, Pdf.W, 6, fill=GREEN)
    pdf.text(lay.left, 40, pick(T("rep.title"), lang), 18, True)
    pdf.text(lay.right, 40, _tx(ctx["name"], lang), 11, True, GREY, align="right")
    lay.y = 54
    info = [(pick(T("rep.sample"), lang), _tx(ctx["name"], lang)),
            (pick(T("rep.device"), lang), ctx["device"]),
            (pick(T("rep.start"), lang), _dt(ctx["started"], lang)),
            (pick(T("rep.end"), lang), _dt(ctx.get("ended"), lang)),
            (pick(T("rep.time"), lang), _hms(ctx.get("elapsed"))),
            (pick(T("rep.status"), lang), _tx(ctx["status"], lang)),
            (pick(T("rep.background"), lang), _tx(ctx["background"], lang))]
    act = ctx.get("activity")
    if act:
        info.append((pick(T("rep.mass"), lang), f"{_n(act['mass_g'], ',.1f', lang)} g"))
        info.append((pick(T("rep.geometry"), lang), _tx(act.get("geometry") or "–", lang)))
        if act.get("kind") in KINDS:
            info.append((pick(T("rep.kind"), lang), pick(T(f"rep.kind.{act['kind']}"), lang)))
    cal_in = ctx.get("calibrate")
    if cal_in:
        info.append((pick(T("rep.cal_material"), lang),
                     pick(T("rep.cal_material_val", m=_n(cal_in["mass_g"], ",.1f", lang), k=_n(cal_in["k_pct"], ".1f", lang)),
                          lang)))
    lay.table([(pick(T("rep.field"), lang), 0.28, "left"), (pick(T("rep.value"), lang), 0.72, "left")],
              [[a, b] for a, b in info])
    res = ctx.get("result") or {}
    lay.heading(pick(T("rep.result"), lang))
    lay.para(_tx(res.get("summary") or T("sum.no_data"), lang), 10, DARK, True)
    nucs = res.get("nuclides") or []
    if nucs:
        rows = []
        for n in nucs:
            name = n.get("name_en") if lang == "en" and n.get("name_en") else n.get("name", n.get("key", ""))
            rows.append([name, pick(T(f"rep.grp.{n.get('group')}"), lang) if n.get("group") in GROUPS else n.get("group", ""),
                         pick(T(f"rep.lvl.{n.get('level')}"), lang) if n.get("level") in LEVELS else n.get("level", ""),
                         f"{_n(n.get('fit_sigma') or n.get('sig') or 0, '.1f', lang)} sigma",
                         ", ".join(_n(x, ",.1f", lang) for x in (n.get("lines_found") or [])[:5])])
        lay.table([(pick(T("rep.col.nuclide"), lang), 0.27, "left"), (pick(T("rep.col.group"), lang), 0.15, "left"),
                   (pick(T("rep.col.level"), lang), 0.16, "left"), (pick(T("rep.col.sig"), lang), 0.14, "right"),
                   (pick(T("rep.col.lines"), lang), 0.28, "left")], rows)
    decay = res.get("decay") or []
    if decay:
        lay.heading(pick(T("rep.decay"), lang))
        rows = [[_tx(x.get("name") or x["key"], lang), _hl(x["half_life_s"], lang),
                 _dt(x["until"], lang) if x.get("seconds") else pick(T("rep.decay_now"), lang)] for x in decay]
        lay.table([(pick(T("rep.col.nuclide"), lang), 0.34, "left"), (pick(T("rep.col.half_life"), lang), 0.22, "right"),
                   (pick(T("rep.col.until"), lang), 0.44, "right")], rows)
        lay.para(pick(T("rep.decay_note"), lang), 8, GREY)
    mat = (act or {}).get("material") if (act or {}).get("kind") == "material" else None
    if mat:
        lay.heading(pick(T("rep.material"), lang))
        rows = [[_tx(it.get("name") or it["key"], lang),
                 f"{_n(it['bq_kg'], ',.1f', lang)} ± {_n(it['sigma'], ',.1f', lang)}" if it["detected"]
                 else pick(T("rep.below", v=_n(it["mda"], ",.1f", lang)), lang), _n(it["mda"], ",.1f", lang)]
                for it in mat["items"]]
        rows += [[_tx(it.get("name") or it["key"], lang), f"{_n(it['bq_kg'], ',.1f', lang)} ± {_n(it['sigma'], ',.1f', lang)}",
                  _n(it["mda"], ",.1f", lang)] for it in act["items"] if it["key"] != "K-40" and it["detected"]]
        lay.table([(pick(T("rep.col.nuclide"), lang), 0.46, "left"), (pick(T("rep.col.activity"), lang), 0.3, "right"),
                   (pick(T("rep.col.mda"), lang), 0.24, "right")], rows)
        idx = (pick(T("rep.index_max", v=_n(mat["index"], ",.2f", lang)), lang) if mat.get("upper_bound") else
               pick(T("rep.index", v=_n(mat["index"], ",.2f", lang), s=_n(mat["index_sigma"], ",.2f", lang)), lang))
        a, b = mat["limits"]
        lay.para(idx, 10, RED if mat["level"] == "high" else DARK, True)
        lay.para(pick(T("rep.usage"), lang) + ": " + pick(T(f"rep.usage.{mat['usage']}"), lang) + " – "
                 + pick(T(f"rep.level.{mat['level']}", a=_n(a, ",.1f", lang), b=_n(b, ",.0f", lang)), lang), 9.5)
        lay.para(pick(T("rep.material_note"), lang), 8, GREY)
    elif act:
        lay.heading(pick(T("rep.activity"), lang))
        rows = []
        for it in act["items"]:
            name = _tx(it.get("name") or it["key"], lang)
            val = (f"{_n(it['bq_kg'], ',.1f', lang)} ± {_n(it['sigma'], ',.1f', lang)}" if it["detected"]
                   else pick(T("rep.below", v=_n(it["mda"], ",.1f", lang)), lang))
            rows.append([name, _n(it["line"], ",.1f", lang), val, _n(it["mda"], ",.1f", lang)])
        lay.table([(pick(T("rep.col.nuclide"), lang), 0.3, "left"), (pick(T("rep.col.line"), lang), 0.18, "right"),
                   (pick(T("rep.col.activity"), lang), 0.3, "right"), (pick(T("rep.col.mda"), lang), 0.22, "right")], rows)
        limit = act["limits"]["general"]
        if act.get("radiocesium_detected"):
            above = act["radiocesium"] > limit
            lay.para(pick(T("rep.cs_sum", v=_n(act["radiocesium"], ",.1f", lang), s=_n(act["radiocesium_sigma"], ",.1f", lang)), lang)
                     + " – " + pick(T("rep.cs_above" if above else "rep.cs_below", limit=_n(limit, ",.0f", lang)), lang),
                     9.5, RED if above else DARK, True)
        else:
            lay.para(pick(T("rep.cs_none", v=_n(act["radiocesium_mda"], ",.1f", lang)), lang), 9.5, DARK, True)
        lay.para(pick(T("rep.act_note", m=_n(act["mass_g"], ",.0f", lang), g=_tx(act.get("geometry") or "–", lang),
                        milk=_n(act["limits"]["milk_infant"], ",.0f", lang)), lang), 8, GREY)
        intake = act.get("intake")
        if intake:
            lay.heading(pick(T("rep.intake"), lang))
            g, kg = _n(intake["g_week"], ",.0f", lang), _n(intake["kg_year"], ",.1f", lang)
            if intake["detected"]:
                lay.para(pick(T("rep.intake_text", g=g, kg=kg, v=_n(intake["usv"], ",.2f", lang),
                                s=_n(intake["sigma"], ",.2f", lang)), lang), 9.5, DARK, True)
            else:
                up = sum(x.get("below") or 0 for x in intake["items"] if x["key"] in ("Cs-137", "Cs-134"))
                lay.para(pick(T("rep.intake_none", g=g, kg=kg, v=_n(up, ",.2f", lang)), lang), 9.5, DARK, True)
            lay.para(pick(T("rep.intake_note"), lang), 8, GREY)
    cal = ctx.get("calibration")
    if cal and cal.get("ok"):
        lay.heading(pick(T("rep.calibration"), lang))
        lay.para(pick(T("rep.cal_text", e=_n(cal["eff_k40"] * 100, ".3f", lang), s=_n(cal["eff_k40"] * cal["rel_sigma"] * 100, ".3f", lang),
                        a=_n(cal["activity_bq"], ",.0f", lang)), lang), 9)
    notes = [_tx(x, lang) for x in (res.get("notes") or [])]
    if ctx.get("error"):
        notes.insert(0, _tx(ctx["error"], lang))
    if notes:
        lay.heading(pick(T("rep.notes"), lang))
        for x in notes:
            lay.para("– " + x, 8.5)
    if ctx.get("sample") and ctx.get("energies"):
        series = [("sample", ctx["sample"], GREEN)]
        if ctx.get("expected"):
            series.append(("bg", ctx["expected"], AMBER))
        lay.heading(pick(T("rep.spectrum"), lang))
        lay.chart(ctx["energies"], series, pick(T("rep.counts"), lang), pick(T("rep.chart_note"), lang))
    total = len(pdf.pages)
    for i, page in enumerate(pdf.pages, 1):
        pdf.cur = page
        pdf.line(48, Pdf.H - 40, Pdf.W - 48, Pdf.H - 40, 0.3, (0.85, 0.87, 0.9))
        pdf.text(48, Pdf.H - 28, footer, 7, color=GREY)
        pdf.text(Pdf.W - 48, Pdf.H - 28, pick(T("rep.page", n=i, m=total), lang), 7, color=GREY, align="right")
    return pdf.build()


GROUPS = ("natürlich", "künstlich", "medizinisch")
KINDS = ("food", "material", "other")
LEVELS = ("sicher", "wahrscheinlich")
