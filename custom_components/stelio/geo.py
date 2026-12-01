"""Pomocniki: parsowanie wifi_info, stref i decyzja o pomijaniu wymuszania GPS."""
from __future__ import annotations
import math


def connected_wifi_mac(location: dict | None) -> str | None:
    """Zwraca MAC routera, do którego podłączony jest zegarek (pole mmac), lub None."""
    if not location:
        return None
    raw = location.get("wifi_info") or ""
    i = raw.find("mmac=")
    if i < 0:
        return None
    rest = raw[i + 5:]
    mac = rest.split(",", 1)[0].strip().lower()
    return mac or None


def parse_macs(text: str) -> set[str]:
    return {m.strip().lower() for m in (text or "").replace(";", ",").split(",") if m.strip()}


def parse_zones(text: str, default_radius: float) -> list[tuple[float, float, float]]:
    """ 'lat,lng,promien; lat,lng' -> [(lat,lng,radius_m), ...] """
    zones: list[tuple[float, float, float]] = []
    for chunk in (text or "").split(";"):
        parts = [p.strip() for p in chunk.split(",") if p.strip()]
        if len(parts) < 2:
            continue
        try:
            lat = float(parts[0]); lng = float(parts[1])
            r = float(parts[2]) if len(parts) >= 3 else default_radius
            zones.append((lat, lng, r))
        except ValueError:
            continue
    return zones


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(a)))


def in_any_zone(location: dict | None, zones: list[tuple[float, float, float]]) -> bool:
    if not location or not zones:
        return False
    try:
        lat = float(location.get("lat")); lng = float(location.get("lng"))
    except (TypeError, ValueError):
        return False
    return any(haversine_m(lat, lng, zlat, zlng) <= zr for zlat, zlng, zr in zones)
