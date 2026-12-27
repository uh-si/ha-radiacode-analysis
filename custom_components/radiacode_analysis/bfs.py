from __future__ import annotations

import math
import re
from datetime import datetime

import aiohttp

URL = "https://www.imis.bfs.de/ogc/opendata/ows"
LATEST = "opendata:odlinfo_odl_1h_latest"
SERIES = "opendata:odlinfo_timeseries_odl_1h"
ATTRIBUTION = "Bundesamt für Strahlenschutz (BfS), Datenlizenz Deutschland – Namensnennung – Version 2.0"
SOURCE_URL = "https://odlinfo.bfs.de"
TIMEOUT = 60
SERIES_N = 168
ELEVATED = 15.0
STALE_S = 6 * 3600
KENN = re.compile(r"^\d{9}$")


MAX_KM = 50.0


class BfsError(Exception):
    pass


def ts(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def station(feature: dict) -> dict | None:
    p = feature.get("properties") or {}
    coords = (feature.get("geometry") or {}).get("coordinates") or []
    if not p.get("kenn") or len(coords) < 2:
        return None
    return {"kenn": str(p["kenn"]), "id": p.get("id"), "name": p.get("name"), "plz": p.get("plz"),
            "status": p.get("site_status"), "height": _num(p.get("height_above_sea")),
            "lon": _num(coords[0]), "lat": _num(coords[1]), "value": _num(p.get("value")),
            "cosmic": _num(p.get("value_cosmic")), "terrestrial": _num(p.get("value_terrestrial")),
            "end": ts(p.get("end_measure")), "unit": p.get("unit"), "validated": p.get("validated")}


def nearest(features: list[dict], lat: float, lon: float, max_km: float = MAX_KM) -> dict | None:
    best = None
    for f in features:
        st = station(f)
        if not st or st["status"] != 1 or st["lat"] is None or st["lon"] is None or st["value"] is None:
            continue
        d = distance_km(lat, lon, st["lat"], st["lon"])
        if best is None or d < best["distance_km"]:
            best = {**st, "distance_km": d}
    return best if best is not None and best["distance_km"] <= max_km else None


def parse_series(data: dict) -> list[tuple[float, float]]:
    out = []
    for f in data.get("features") or []:
        p = f.get("properties") or {}
        t, v = ts(p.get("end_measure")), _num(p.get("value"))
        if t is not None and v is not None and v > 0:
            out.append((t, v))
    out.sort()
    return out


def median(values: list[float]) -> float | None:
    v = sorted(values)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def compare(own_rate: float | None, own_base: float | None, st_rate: float | None, st_base: float | None) -> dict:
    out = {"own_change": None, "station_change": None, "state": None}
    if own_rate is not None and own_base:
        out["own_change"] = round((own_rate / own_base - 1) * 100, 1)
    if st_rate is not None and st_base:
        out["station_change"] = round((st_rate / st_base - 1) * 100, 1)
    if out["own_change"] is None or out["station_change"] is None:
        return out
    own_up, st_up = out["own_change"] >= ELEVATED, out["station_change"] >= ELEVATED
    out["state"] = "regional" if own_up and st_up else "local" if own_up else "station" if st_up else "normal"
    return out


def _params(layer: str, **extra) -> dict:
    return {"service": "WFS", "version": "1.1.0", "request": "GetFeature", "typeName": layer,
            "outputFormat": "application/json", **extra}


async def _get(session: aiohttp.ClientSession, params: dict) -> dict:
    try:
        async with session.get(URL, params=params, timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as resp:
            if resp.status != 200:
                raise BfsError(f"HTTP {resp.status}")
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise BfsError(str(err) or type(err).__name__) from err
    if not isinstance(data, dict):
        raise BfsError("unexpected answer")
    return data


async def fetch_all(session: aiohttp.ClientSession) -> list[dict]:
    return (await _get(session, _params(LATEST))).get("features") or []


async def fetch_station(session: aiohttp.ClientSession, kenn: str) -> dict | None:
    if not KENN.match(kenn or ""):
        raise BfsError("invalid station id")
    feats = (await _get(session, _params(LATEST, CQL_FILTER=f"kenn='{kenn}'"))).get("features") or []
    return station(feats[0]) if feats else None


async def fetch_series(session: aiohttp.ClientSession, kenn: str) -> list[tuple[float, float]]:
    if not KENN.match(kenn or ""):
        raise BfsError("invalid station id")
    data = await _get(session, _params(SERIES, viewparams=f"kenn:{kenn}", sortBy="end_measure D",
                                       maxFeatures=str(SERIES_N)))
    return parse_series(data)
