"""Current conditions and short-range forecast for a coordinate.

Provider: Open-Meteo Forecast API  (https://api.open-meteo.com/v1/forecast)
Free, keyless, HTTPS. Uses WMO weather interpretation codes.
"""

from dataclasses import dataclass, field, asdict

from site_dashboard.api_client import ApiError, get_json

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

CURRENT_FIELDS = [
    "temperature_2m", "relative_humidity_2m", "apparent_temperature",
    "precipitation", "weather_code", "wind_speed_10m", "wind_gusts_10m",
]
DAILY_FIELDS = [
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "precipitation_probability_max", "precipitation_sum",
    "wind_gusts_10m_max", "sunrise", "sunset",
]

# WMO weather interpretation codes (subset used by Open-Meteo)
WMO_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snowfall", 73: "Moderate snowfall", 75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}
THUNDERSTORM_CODES = {95, 96, 99}


def describe_code(code):
    return WMO_CODES.get(code, f"Unknown (code {code})")


@dataclass
class CurrentWeather:
    time: str
    temperature_c: float
    feels_like_c: float
    humidity_pct: float
    precipitation_mm: float
    wind_speed_kmh: float
    wind_gusts_kmh: float
    weather_code: int
    description: str


@dataclass
class DailyForecast:
    date: str
    weather_code: int
    description: str
    temp_max_c: float
    temp_min_c: float
    precip_probability_pct: float
    precip_sum_mm: float
    wind_gusts_max_kmh: float
    sunrise: str
    sunset: str


@dataclass
class WeatherReport:
    timezone: str
    current: CurrentWeather
    daily: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def _num(value, default=0.0):
    """Open-Meteo may return null for some values; treat them as 0."""
    return default if value is None else value


def parse_forecast(data):
    try:
        cur = data["current"]
        code = int(_num(cur.get("weather_code"), 0))
        current = CurrentWeather(
            time=cur.get("time", ""),
            temperature_c=_num(cur.get("temperature_2m")),
            feels_like_c=_num(cur.get("apparent_temperature")),
            humidity_pct=_num(cur.get("relative_humidity_2m")),
            precipitation_mm=_num(cur.get("precipitation")),
            wind_speed_kmh=_num(cur.get("wind_speed_10m")),
            wind_gusts_kmh=_num(cur.get("wind_gusts_10m")),
            weather_code=code,
            description=describe_code(code),
        )

        d = data.get("daily") or {}
        days = []
        for i, date in enumerate(d.get("time", [])):
            dcode = int(_num(d["weather_code"][i], 0))
            days.append(DailyForecast(
                date=date,
                weather_code=dcode,
                description=describe_code(dcode),
                temp_max_c=_num(d["temperature_2m_max"][i]),
                temp_min_c=_num(d["temperature_2m_min"][i]),
                precip_probability_pct=_num(d["precipitation_probability_max"][i]),
                precip_sum_mm=_num(d["precipitation_sum"][i]),
                wind_gusts_max_kmh=_num(d["wind_gusts_10m_max"][i]),
                sunrise=d["sunrise"][i],
                sunset=d["sunset"][i],
            ))
        return WeatherReport(timezone=data.get("timezone", ""), current=current, daily=days)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ApiError("open-meteo", f"Unexpected response format: {exc}") from exc


def get_weather(latitude, longitude, days=3):
    """Fetch current conditions and a `days`-day forecast for a coordinate."""
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError(f"Invalid coordinates: {latitude}, {longitude}")
    if not 1 <= days <= 7:
        raise ValueError("Forecast days must be between 1 and 7")
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": ",".join(CURRENT_FIELDS),
        "daily": ",".join(DAILY_FIELDS),
        "timezone": "auto",
        "forecast_days": days,
        "wind_speed_unit": "kmh",
    }
    return parse_forecast(get_json("open-meteo", FORECAST_URL, params=params))
