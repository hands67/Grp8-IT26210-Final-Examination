"""Orchestrates the API calls and builds a complete site status report.

This is the single entry point used by both the CLI and the web dashboard.
"""

from datetime import datetime, timezone

from site_dashboard.assessment import assess
from site_dashboard.geocoding import locate_place
from site_dashboard.geolocation import locate_ip
from site_dashboard.weather import get_weather


def build_site_report(ip=None, place=None, days=3):
    """Collect location, weather and readiness data for one site.

    Exactly one lookup mode is used:
      * place given -> forward geocode the name (Open-Meteo Geocoding)
      * otherwise   -> geolocate the IP; empty IP = this machine's public IP
    Returns a plain dict that is ready for JSON serialisation.
    """
    if place:
        location = locate_place(place)
    else:
        location = locate_ip(ip or "")

    weather = get_weather(location.latitude, location.longitude, days=days)
    readiness = assess(weather)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": {"ip": ip or "", "place": place or ""},
        "location": location.to_dict(),
        "location_label": location.label,
        "weather": weather.to_dict(),
        "assessment": readiness.to_dict(),
    }
