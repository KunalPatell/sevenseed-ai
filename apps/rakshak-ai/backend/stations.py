# -*- coding: utf-8 -*-
"""Real police-station lookup from OpenStreetMap (Overpass API).

Only data that OpenStreetMap contributors have mapped is returned. A phone
number is shown only when OSM has one; nothing is guessed.
"""
import json
import math
import time
import urllib.parse
import urllib.request

AHMEDABAD = (23.0225, 72.5714)
_CACHE: dict = {}
_ENDPOINTS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]


def _km(a, b):
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _fetch(query: str) -> dict:
    last = None
    for url in _ENDPOINTS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": query}).encode(),
                                         headers={"User-Agent": "RakshakAI-station-finder/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # try the next mirror
            last = e
    raise RuntimeError(f"OpenStreetMap lookup failed: {type(last).__name__}")


def _nominatim(lat: float, lon: float, radius_km: float) -> list:
    """Fallback when every Overpass server is busy: OSM's Nominatim search (same data)."""
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.2, math.cos(math.radians(lat))))
    params = urllib.parse.urlencode({"format": "jsonv2", "amenity": "police", "bounded": 1, "limit": 40,
                                     "extratags": 1, "addressdetails": 1,
                                     "viewbox": f"{lon - dlon},{lat + dlat},{lon + dlon},{lat - dlat}"})
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + params,
                                 headers={"User-Agent": "RakshakAI-station-finder/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        items = json.loads(r.read().decode("utf-8"))
    out = []
    for it in items:
        a = it.get("address") or {}
        t = dict(it.get("extratags") or {})
        t.update({"name": it.get("name") or "", "addr:street": a.get("road", ""),
                  "addr:suburb": a.get("suburb") or a.get("neighbourhood", ""), "addr:city": a.get("city") or a.get("town", "")})
        out.append({"type": it.get("osm_type"), "id": it.get("osm_id"), "lat": float(it["lat"]), "lon": float(it["lon"]),
                    "tags": {k: v for k, v in t.items() if v}})
    return out


_GEO_CACHE: dict = {}


def geocode(place: str):
    """Place name or PIN code in India -> (lat, lon, label), via OSM Nominatim. None if not found."""
    key = place.strip().lower()
    if key in _GEO_CACHE:
        return _GEO_CACHE[key]
    params = urllib.parse.urlencode({"format": "jsonv2", "q": place, "countrycodes": "in", "limit": 1})
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + params,
                                 headers={"User-Agent": "RakshakAI-station-finder/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        items = json.loads(r.read().decode("utf-8"))
    out = (float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("display_name", place)) if items else None
    _GEO_CACHE[key] = out
    return out


def nearby(lat: float, lon: float, radius_km: float = 6.0, limit: int = 12) -> list:
    radius_km = max(1.0, min(radius_km, 25.0))
    key = (round(lat, 2), round(lon, 2), radius_km)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 6 * 3600:
        rows = hit[1]
    else:
        q = (f"[out:json][timeout:20];(node[amenity=police](around:{int(radius_km * 1000)},{lat},{lon});"
             f"way[amenity=police](around:{int(radius_km * 1000)},{lat},{lon}););out center tags;")
        try:
            data = _fetch(q)
        except Exception:
            data = {"elements": _nominatim(lat, lon, radius_km)}
        rows = []
        for el in data.get("elements", []):
            t = el.get("tags", {})
            plat = el.get("lat") or (el.get("center") or {}).get("lat")
            plon = el.get("lon") or (el.get("center") or {}).get("lon")
            if plat is None or plon is None:
                continue
            addr = ", ".join(x for x in [t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:suburb"),
                                          t.get("addr:city")] if x)
            rows.append({
                "name": t.get("name:en") or t.get("name") or "Police (name not mapped)",
                "address": addr or "",
                "phone": t.get("phone") or t.get("contact:phone") or "",
                "lat": plat, "lng": plon,
                "osm_url": f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}",
                "directions_url": f"https://www.google.com/maps/dir/?api=1&destination={plat},{plon}",
            })
        _CACHE[key] = (time.time(), rows)
    out = []
    for r in rows:
        d = dict(r)
        d["distance_km"] = round(_km((lat, lon), (r["lat"], r["lng"])), 2)
        out.append(d)
    out.sort(key=lambda x: x["distance_km"])
    kept = []
    for d in out:  # the same station is sometimes mapped as both a point and a building
        if any(k["name"].lower() == d["name"].lower() and _km((k["lat"], k["lng"]), (d["lat"], d["lng"])) < 1.2 for k in kept):
            continue
        kept.append(d)
    return kept[:limit]
