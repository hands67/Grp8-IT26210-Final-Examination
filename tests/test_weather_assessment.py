import unittest
from unittest import mock

from site_dashboard import weather
from site_dashboard.api_client import ApiError
from site_dashboard.assessment import CAUTION, GO, NO_GO, assess, worst
from tests import fixtures


class WeatherParsingTests(unittest.TestCase):

    def test_parse_forecast(self):
        report = weather.parse_forecast(fixtures.forecast())
        self.assertEqual(report.timezone, "Asia/Manila")
        self.assertEqual(report.current.description, "Mainly clear")
        self.assertEqual(len(report.daily), 2)
        self.assertEqual(report.daily[1].description, "Overcast")
        self.assertEqual(report.daily[0].sunrise, "2026-12-03T05:58")

    def test_null_values_become_zero(self):
        data = fixtures.forecast()
        data["current"]["precipitation"] = None
        self.assertEqual(weather.parse_forecast(data).current.precipitation_mm, 0.0)

    def test_malformed_response(self):
        with self.assertRaises(ApiError):
            weather.parse_forecast({"daily": {}})

    def test_unknown_wmo_code(self):
        self.assertIn("Unknown", weather.describe_code(42))

    def test_invalid_coordinates(self):
        with self.assertRaises(ValueError):
            weather.get_weather(95, 0)
        with self.assertRaises(ValueError):
            weather.get_weather(0, 200)

    def test_invalid_days(self):
        with self.assertRaises(ValueError):
            weather.get_weather(10, 120, days=10)

    @mock.patch.object(weather, "get_json", return_value=fixtures.forecast())
    def test_request_parameters(self, get_json):
        weather.get_weather(10.3, 123.9, days=2)
        args, kwargs = get_json.call_args
        self.assertEqual(args[1], weather.FORECAST_URL)
        self.assertEqual(kwargs["params"]["forecast_days"], 2)
        self.assertIn("wind_gusts_10m", kwargs["params"]["current"])


class AssessmentTests(unittest.TestCase):

    def _assess(self, **kw):
        return assess(weather.parse_forecast(fixtures.forecast(**kw)))

    def test_calm_day_is_go(self):
        result = self._assess()
        self.assertEqual(result.verdict, GO)
        self.assertEqual(result.findings[0].category, "General")

    def test_thunderstorm_is_no_go(self):
        result = self._assess(weather_code=95)
        self.assertEqual(result.verdict, NO_GO)
        self.assertIn("Lightning", [f.category for f in result.findings])

    def test_forecast_thunderstorm_today_is_no_go(self):
        self.assertEqual(self._assess(day_code=96).verdict, NO_GO)

    def test_wind_thresholds(self):
        self.assertEqual(self._assess(gust=45, day_gust=45).verdict, CAUTION)
        self.assertEqual(self._assess(gust=20, day_gust=65).verdict, NO_GO)

    def test_rain_thresholds(self):
        self.assertEqual(self._assess(rain_prob=55).verdict, CAUTION)
        self.assertEqual(self._assess(rain_prob=90).verdict, NO_GO)

    def test_heat_cold_humidity_are_caution(self):
        self.assertEqual(self._assess(tmax=37).verdict, CAUTION)
        self.assertEqual(self._assess(temp=2, tmin=-3).verdict, CAUTION)
        self.assertEqual(self._assess(humidity=92).verdict, CAUTION)

    def test_multiple_findings_take_worst(self):
        result = self._assess(humidity=92, rain_prob=95)
        self.assertEqual(result.verdict, NO_GO)
        self.assertGreaterEqual(len(result.findings), 2)

    def test_worst_helper(self):
        self.assertEqual(worst([GO, CAUTION, GO]), CAUTION)
        self.assertEqual(worst([]), GO)


if __name__ == "__main__":
    unittest.main()
