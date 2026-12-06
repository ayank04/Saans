"""
Geospatial utility functions using geodesic (Haversine) calculations.
Avoids treating WGS84 (SRID 4326) latitude/longitude degrees as planar distances.
"""

import math
import re
import struct
from typing import Optional, Tuple

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def extract_coordinates(location) -> Tuple[Optional[float], Optional[float]]:
    """
    Safely extract (longitude, latitude) from a GeoAlchemy2 Geometry column.
    Supports WKBElement bytes, WKTElement string, or string representation.
    Returns (None, None) if location is missing, null, or malformed.
    """
    if location is None:
        return None, None

    try:
        data = getattr(location, "data", None)

        # GeoAlchemy2 WKBElement (raw bytes)
        if isinstance(data, (bytes, bytearray)):
            b = bytes(data)
            if len(b) >= 21:
                endian = "<" if b[0] == 1 else ">"
                geom_type = struct.unpack(endian + "I", b[1:5])[0]
                offset = 9 if (geom_type & 0x20000000) else 5
                lon, lat = struct.unpack(endian + "dd", b[offset:offset + 16])
                return float(lon), float(lat)

        # WKT string or WKTElement (e.g. 'POINT(77.6234 12.9176)')
        str_val = str(data if data is not None else location)
        if "POINT" in str_val.upper():
            clean = re.sub(r"[^\d\.\-\s]", " ", str_val).strip()
            parts = clean.split()
            if len(parts) >= 2:
                return float(parts[0]), float(parts[1])
    except Exception:
        pass

    return None, None
