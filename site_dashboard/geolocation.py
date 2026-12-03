"""IP geolocation: resolves a public IP address to a physical location.

Primary provider : ipapi.co   (https://ipapi.co/{ip}/json/)
Fallback provider: ipwho.is   (https://ipwho.is/{ip})

Both are free, keyless and served over HTTPS. Each provider's JSON is
normalised into the same SiteLocation structure so the rest of the
application never depends on a specific vendor's field names.
"""

import ipaddress
from dataclasses import dataclass, asdict

from site_dashboard.api_client import ApiError, get_json

IPAPI_URL = "https://ipapi.co/{ip}json/"
IPWHOIS_URL = "https://ipwho.is/{ip}"


@dataclass
class SiteLocation:
    ip: str
    city: str
    region: str
    country: str
    latitude: float
    longitude: float
    timezone: str
    isp: str
    asn: str
    source: str

    def to_dict(self):
        return asdict(self)

    @property
    def label(self):
        parts = [p for p in (self.city, self.region, self.country) if p]
        return ", ".join(parts) or "Unknown location"


def validate_ip(ip):
    """Return the IP as a string if it is a valid, public IPv4/IPv6 address.

    An empty value means "my own public IP" and is allowed.
    :raises ValueError: for malformed, private, loopback or reserved addresses
    """
    if not ip:
        return ""
    try:
        addr = ipaddress.ip_address(ip.strip())
    except ValueError as exc:
        raise ValueError(f"'{ip}' is not a valid IP address") from exc
    if not addr.is_global:
        raise ValueError(
            f"{addr} is a private/reserved address and cannot be geolocated; "
            "use the site's public (WAN) IP instead")
    return str(addr)


def parse_ipapi(data):
    """Normalise an ipapi.co JSON response."""
    if data.get("error"):
        raise ApiError("ipapi.co", data.get("reason", "Unknown error"))
    try:
        return SiteLocation(
            ip=data["ip"],
            city=data.get("city") or "",
            region=data.get("region") or "",
            country=data.get("country_name") or "",
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            timezone=data.get("timezone") or "",
            isp=data.get("org") or "",
            asn=data.get("asn") or "",
            source="ipapi.co",
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError("ipapi.co", f"Unexpected response format: {exc}") from exc


def parse_ipwhois(data):
    """Normalise an ipwho.is JSON response."""
    if not data.get("success", False):
        raise ApiError("ipwho.is", data.get("message", "Unknown error"))
    try:
        connection = data.get("connection") or {}
        timezone = data.get("timezone") or {}
        asn = connection.get("asn")
        return SiteLocation(
            ip=data["ip"],
            city=data.get("city") or "",
            region=data.get("region") or "",
            country=data.get("country") or "",
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            timezone=timezone.get("id", "") if isinstance(timezone, dict) else "",
            isp=connection.get("isp") or connection.get("org") or "",
            asn=f"AS{asn}" if asn else "",
            source="ipwho.is",
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError("ipwho.is", f"Unexpected response format: {exc}") from exc


def locate_ip(ip=""):
    """Geolocate an IP (or the caller's own public IP when ip is empty).

    Tries ipapi.co first and falls back to ipwho.is if it fails or is
    rate-limited.
    """
    ip = validate_ip(ip)
    errors = []

    try:
        path = f"{ip}/" if ip else ""
        return parse_ipapi(get_json("ipapi.co", IPAPI_URL.format(ip=path)))
    except ApiError as exc:
        errors.append(str(exc))

    try:
        return parse_ipwhois(get_json("ipwho.is", IPWHOIS_URL.format(ip=ip)))
    except ApiError as exc:
        errors.append(str(exc))

    raise ApiError("geolocation", "All providers failed: " + " | ".join(errors))
