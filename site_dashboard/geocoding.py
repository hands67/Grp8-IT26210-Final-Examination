"""Forward geocoding: resolves a site/city name to coordinates.

Provider: Open-Meteo Geocoding API
          https://geocoding-api.open-meteo.com/v1/search
Lets engineers look up a site by name (e.g. "Cebu City") when they do not
know its public IP address.
"""

from site_dashboard.api_client import ApiError, get_json
from site_dashboard.geolocation import SiteLocation

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


def parse_geocoding(data, query):
    results = data.get("results") or []
    if not results:
        raise ApiError("open-meteo-geocoding", f"No location found for '{query}'")
    top = results[0]
    try:
        return SiteLocation(
            ip="",
            city=top.get("name") or "",
            region=top.get("admin1") or "",
            country=top.get("country") or "",
            latitude=float(top["latitude"]),
            longitude=float(top["longitude"]),
            timezone=top.get("timezone") or "",
            isp="",
            asn="",
            source="open-meteo-geocoding",
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError("open-meteo-geocoding", f"Unexpected response format: {exc}") from exc


def locate_place(name):
    """Look up a place name and return the best match as a SiteLocation."""
    name = (name or "").strip()
    if not name:
        raise ValueError("A site/city name is required")
    params = {"name": name, "count": 1, "language": "en", "format": "json"}
    return parse_geocoding(get_json("open-meteo-geocoding", GEOCODING_URL, params=params), name)
