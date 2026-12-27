from __future__ import annotations

import gzip
import json
import math
import re
from pathlib import Path

from .i18n import T

_HERE = Path(__file__).parent
STABLE = -1


def _hl(v: float | None) -> float | None:
    return None if v is None or v == math.inf else float(v)


class NuclideDB:

    def __init__(self, path: Path | None = None, library: Path | None = None) -> None:
        with gzip.open(path or _HERE / "nuclides.json.gz", "rt", encoding="utf-8") as f:
            raw = json.load(f)
        self.source = T("db.source")
        self.nuclides: dict[str, list] = raw["nuclides"]
        self.transitions: dict[str, list] = raw["transitions"]
        self.lines: dict[str, list] = raw["lines"]
        self.annihilation: dict[str, float] = raw.get("annihilation", {})
        with open(library or _HERE / "library.json", encoding="utf-8") as f:
            self.library: dict[str, dict] = json.load(f)
        self._chain_cache: dict[tuple, dict[float, float]] = {}
        self.line_count = sum(len(v) for v in self.lines.values())
        self._wiki_path = _HERE / "wiki.json.gz"
        self._wiki: dict[str, dict] | None = None

    @property
    def wiki(self) -> dict[str, dict]:
        if self._wiki is None:
            try:
                with gzip.open(self._wiki_path, "rt", encoding="utf-8") as f:
                    self._wiki = json.load(f)["entries"]
            except (OSError, ValueError, KeyError):
                self._wiki = {}
        return self._wiki

    def wiki_list(self) -> list[dict]:
        out = []
        for sym, w in self.wiki.items():
            if sym not in self.nuclides:
                continue
            top = sorted(self.practical_lines(sym).items(), key=lambda x: -x[1])
            keys = []
            for e, i in top:
                if i >= 0.005 and e >= 30 and all(abs(e - k) >= 4 for k in keys):
                    keys.append(e)
                if len(keys) == 3:
                    break
            out.append({"symbol": sym, "name": self.pretty(sym), "title": w.get("title"), "cat": w["cat"], "half_life": _hl(self.half_life(sym)),
                        "lines": [round(e, 1) for e in keys]})
        out.sort(key=lambda x: (self.nuclides[x["symbol"]][0], self.nuclides[x["symbol"]][1]))
        return out

    def half_life(self, sym: str) -> float | None:
        n = self.nuclides.get(sym)
        if not n or n[3] is None:
            return None
        return math.inf if n[3] == STABLE else float(n[3])

    def own_lines(self, sym: str) -> dict[float, float]:
        out = {float(e): float(i) for e, i in self.lines.get(sym, [])}
        a = self.annihilation.get(sym)
        if a:
            out[511.0] = out.get(511.0, 0.0) + float(a)
        return out

    def chain_lines(self, parent: str, stop: tuple[str, ...] = ()) -> dict[float, float]:
        key = (parent, stop)
        if key in self._chain_cache:
            return self._chain_cache[key]
        tot: dict[float, float] = {}
        root_hl = self.half_life(parent) or math.inf

        def walk(sym: str, weight: float, depth: int) -> None:
            if depth > 40 or weight < 1e-6:
                return
            for e, i in self.own_lines(sym).items():
                tot[e] = tot.get(e, 0.0) + i * weight
            for child, br, _mode in self.transitions.get(sym, []):
                if not child or child in stop or br <= 0:
                    continue
                hl = self.half_life(child)
                if hl is None or hl == math.inf:
                    continue
                if root_hl != math.inf and hl > 0.5 * root_hl:
                    continue
                walk(child, weight * br, depth + 1)

        walk(parent, 1.0, 0)
        self._chain_cache[key] = tot
        return tot

    def practical_lines(self, parent: str, max_child_hl: float = 2.0e8) -> dict[float, float]:
        tot: dict[float, float] = {}

        def walk(sym: str, weight: float, depth: int) -> None:
            if depth > 40 or weight < 1e-6:
                return
            for e, i in self.own_lines(sym).items():
                tot[e] = tot.get(e, 0.0) + i * weight
            for child, br, _mode in self.transitions.get(sym, []):
                hl = self.half_life(child) if child else None
                if not child or br <= 0 or hl is None or hl == math.inf or hl > max_child_hl:
                    continue
                walk(child, weight * br, depth + 1)

        walk(parent, 1.0, 0)
        return tot

    def library_lines(self, key: str) -> dict[float, float]:
        entry = self.library[key]
        if entry.get("lines"):
            return {float(e): float(i) for e, i in entry["lines"]}
        return self.chain_lines(entry["parent"], tuple(entry.get("stop", ())))

    @staticmethod
    def pretty(sym: str) -> str:
        m = re.match(r"([A-Za-z]+)(\d+)(m\d*)?$", sym)
        return f"{m.group(1)}-{m.group(2)}{m.group(3) or ''}" if m else sym

    @staticmethod
    def normalize(text: str) -> str:
        return re.sub(r"[\s\-_]", "", text).lower()

    def search(self, query: str, gamma_only: bool = True, min_half_life: float = 0.0,
               limit: int = 60) -> list[dict]:
        q = query.strip()
        out: list[dict] = []
        energy = None
        try:
            energy = float(q.replace(",", ".").lower().replace("kev", ""))
        except ValueError:
            pass
        if energy is not None:
            return self.lookup(energy, window=max(3.0, energy * 0.01), min_intensity=0.01,
                               min_half_life=min_half_life, limit=limit)
        nq = self.normalize(q)
        for sym, n in self.nuclides.items():
            if nq and not self.normalize(sym).startswith(nq) and not self.normalize(self.pretty(sym)).startswith(nq):
                continue
            hl = self.half_life(sym)
            if gamma_only and sym not in self.lines:
                continue
            if hl is None or (hl != math.inf and hl < min_half_life):
                continue
            out.append({"symbol": sym, "name": self.pretty(sym), "half_life": _hl(hl), "stable": hl == math.inf,
                        "Z": n[0], "A": n[1], "gamma": sym in self.lines})
        out.sort(key=lambda x: (x["Z"], x["A"], x["symbol"]))
        return out[:limit]

    def lookup(self, energy: float, window: float, min_intensity: float = 0.02,
               min_half_life: float = 3600.0, limit: int = 40) -> list[dict]:
        out = []
        for sym in set(self.lines) | set(self.annihilation):
            hl = self.half_life(sym)
            if hl is None or (hl != math.inf and hl < min_half_life):
                continue
            for e, i in self.own_lines(sym).items():
                if abs(e - energy) <= window and i >= min_intensity:
                    out.append({"symbol": sym, "name": self.pretty(sym), "energy": e,
                                "intensity": i, "half_life": _hl(hl), "stable": hl == math.inf,
                                "annihilation": e == 511.0 and sym in self.annihilation})
        out.sort(key=lambda x: -x["intensity"])
        return out[:limit]

    def detail(self, sym: str) -> dict | None:
        if sym not in self.nuclides:
            return None
        n = self.nuclides[sym]
        decays = []
        for child, br, mode in self.transitions.get(sym, []):
            decays.append({"child": child, "child_name": self.pretty(child) if child else None,
                           "branch": br, "mode": mode,
                           "child_half_life": _hl(self.half_life(child)) if child else None})
        own = sorted(self.own_lines(sym).items(), key=lambda x: -x[1])[:40]
        chain = sorted(self.chain_lines(sym).items(), key=lambda x: -x[1])[:40]
        prac = self.practical_lines(sym)
        prac = sorted(prac.items(), key=lambda x: -x[1])[:40] if set(prac) - set(self.own_lines(sym)) else []
        lib = next((dict(k=k, **v) for k, v in self.library.items() if v.get("parent") == sym and not v.get("stop")), None)
        return {"symbol": sym, "name": self.pretty(sym), "Z": n[0], "A": n[1], "isomer": n[2],
                "half_life": _hl(self.half_life(sym)), "stable": self.half_life(sym) == math.inf, "decays": decays,
                "positrons": self.annihilation.get(sym, 0.0) / 2,
                "lines": [{"energy": e, "intensity": i} for e, i in own],
                "chain_lines": [{"energy": e, "intensity": i} for e, i in chain],
                "practical_lines": [{"energy": e, "intensity": i} for e, i in prac],
                "library": lib, "source": self.source, "wiki": self.wiki.get(sym)}
