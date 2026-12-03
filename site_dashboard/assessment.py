"""Provisioning-readiness assessment.

Turns raw weather data into actionable guidance for field/network engineers.
Each rule produces a Finding with a severity; the overall verdict is the
worst severity found:

    GO       - no environmental concerns
    CAUTION  - work can proceed with precautions
    NO-GO    - postpone outdoor / rooftop / tower work
"""

from dataclasses import dataclass, asdict

from site_dashboard.weather import THUNDERSTORM_CODES

GO, CAUTION, NO_GO = "GO", "CAUTION", "NO-GO"
_RANK = {GO: 0, CAUTION: 1, NO_GO: 2}

# Thresholds (km/h, %, deg C). Tuned for typical outdoor telecom work.
GUST_CAUTION = 40
GUST_NO_GO = 60
RAIN_PROB_CAUTION = 50
RAIN_PROB_NO_GO = 80
HEAT_CAUTION = 35
COLD_CAUTION = 0
HUMIDITY_CAUTION = 85


@dataclass
class Finding:
    severity: str
    category: str
    message: str


@dataclass
class Assessment:
    verdict: str
    findings: list

    def to_dict(self):
        return asdict(self)


def worst(severities):
    return max(severities, key=_RANK.__getitem__, default=GO)


def assess(report):
    """Evaluate a WeatherReport and return an Assessment."""
    findings = []
    cur = report.current
    today = report.daily[0] if report.daily else None

    # Lightning: the single biggest hazard for tower and rooftop work.
    codes_now = {cur.weather_code} | ({today.weather_code} if today else set())
    if codes_now & THUNDERSTORM_CODES:
        findings.append(Finding(NO_GO, "Lightning",
                                "Thunderstorm present or forecast today; suspend tower, "
                                "rooftop and outdoor cabling work."))

    # Wind
    gust = max(cur.wind_gusts_kmh, today.wind_gusts_max_kmh if today else 0)
    if gust >= GUST_NO_GO:
        findings.append(Finding(NO_GO, "Wind",
                                f"Gusts up to {gust:.0f} km/h; unsafe for antenna/dish "
                                "alignment and work at height."))
    elif gust >= GUST_CAUTION:
        findings.append(Finding(CAUTION, "Wind",
                                f"Gusts up to {gust:.0f} km/h; secure equipment and "
                                "re-verify microwave/antenna alignment after work."))

    # Rain
    if today:
        prob = today.precip_probability_pct
        if prob >= RAIN_PROB_NO_GO:
            findings.append(Finding(NO_GO, "Rain",
                                    f"{prob:.0f}% chance of rain ({today.precip_sum_mm:.1f} mm); "
                                    "postpone outdoor fiber splicing and open-enclosure work."))
        elif prob >= RAIN_PROB_CAUTION:
            findings.append(Finding(CAUTION, "Rain",
                                    f"{prob:.0f}% chance of rain; bring weatherproof "
                                    "enclosures and seal all outdoor connectors."))

    # Temperature
    if cur.temperature_c >= HEAT_CAUTION or (today and today.temp_max_c >= HEAT_CAUTION):
        hi = max(cur.temperature_c, today.temp_max_c if today else cur.temperature_c)
        findings.append(Finding(CAUTION, "Heat",
                                f"High of {hi:.0f} C; check cabinet/IDF cooling capacity "
                                "and equipment operating limits."))
    if cur.temperature_c <= COLD_CAUTION or (today and today.temp_min_c <= COLD_CAUTION):
        findings.append(Finding(CAUTION, "Cold",
                                "Freezing temperatures; allow equipment to acclimatise "
                                "before power-on to avoid condensation."))

    # Humidity
    if cur.humidity_pct >= HUMIDITY_CAUTION:
        findings.append(Finding(CAUTION, "Humidity",
                                f"Relative humidity {cur.humidity_pct:.0f}%; ESD and "
                                "condensation risk - keep gear sealed until installation."))

    if not findings:
        findings.append(Finding(GO, "General",
                                "No environmental concerns detected for provisioning."))

    return Assessment(verdict=worst(f.severity for f in findings), findings=findings)
