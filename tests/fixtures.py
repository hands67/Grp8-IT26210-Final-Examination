"""Sample API responses (trimmed from real responses) used by the unit tests.

Tests never call the real internet; they feed these payloads through the
parsers and mock out the HTTP layer.
"""

IPAPI_OK = {
    "ip": "8.8.8.8", "city": "Mountain View", "region": "California",
    "country_name": "United States", "latitude": 37.42301, "longitude": -122.083352,
    "timezone": "America/Los_Angeles", "asn": "AS15169", "org": "GOOGLE",
}

IPAPI_RATE_LIMITED = {"error": True, "reason": "RateLimited", "message": "Too many requests"}

IPWHOIS_OK = {
    "ip": "1.1.1.1", "success": True, "city": "Sydney", "region": "New South Wales",
    "country": "Australia", "latitude": -33.8688197, "longitude": 151.2092955,
    "connection": {"asn": 13335, "org": "APNIC Research", "isp": "Cloudflare, Inc."},
    "timezone": {"id": "Australia/Sydney"},
}

IPWHOIS_FAIL = {"ip": "1.1.1.1", "success": False, "message": "Invalid IP address"}

GEOCODING_OK = {
    "results": [{
        "name": "Cebu City", "latitude": 10.31672, "longitude": 123.89071,
        "country": "Philippines", "admin1": "Central Visayas", "timezone": "Asia/Manila",
    }]
}

GEOCODING_EMPTY = {"generationtime_ms": 0.5}


def forecast(weather_code=1, temp=28.0, humidity=70, gust=15.0,
             day_gust=20.0, rain_prob=10, tmax=31.0, tmin=24.0, day_code=1):
    return {
        "timezone": "Asia/Manila",
        "current": {
            "time": "2026-12-03T13:00", "temperature_2m": temp,
            "relative_humidity_2m": humidity, "apparent_temperature": temp + 2,
            "precipitation": 0.0, "weather_code": weather_code,
            "wind_speed_10m": 8.0, "wind_gusts_10m": gust,
        },
        "daily": {
            "time": ["2026-12-03", "2026-12-04"],
            "weather_code": [day_code, 3],
            "temperature_2m_max": [tmax, 30.0],
            "temperature_2m_min": [tmin, 23.5],
            "precipitation_probability_max": [rain_prob, 20],
            "precipitation_sum": [0.0, 0.4],
            "wind_gusts_10m_max": [day_gust, 18.0],
            "sunrise": ["2026-12-03T05:58", "2026-12-04T05:59"],
            "sunset": ["2026-12-03T17:24", "2026-12-04T17:24"],
        },
    }
