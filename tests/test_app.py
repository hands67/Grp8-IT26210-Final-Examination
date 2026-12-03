"""Integration-style tests for the dashboard orchestrator, CLI and web app.

All external HTTP is mocked, so these run offline (e.g. inside Jenkins).
"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from site_dashboard import cli, dashboard, geocoding, geolocation, weather
from site_dashboard.api_client import ApiError
from site_dashboard.web import create_app
from tests import fixtures


def mock_apis(test_func):
    """Decorator: patch every provider's get_json with canned data."""
    patches = [
        mock.patch.object(geolocation, "get_json", return_value=fixtures.IPAPI_OK),
        mock.patch.object(geocoding, "get_json", return_value=fixtures.GEOCODING_OK),
        mock.patch.object(weather, "get_json", return_value=fixtures.forecast()),
    ]
    for p in reversed(patches):
        test_func = p(test_func)
    return test_func


class DashboardTests(unittest.TestCase):

    @mock_apis
    def test_report_by_ip(self, *_):
        report = dashboard.build_site_report(ip="8.8.8.8")
        self.assertEqual(report["location"]["source"], "ipapi.co")
        self.assertEqual(report["assessment"]["verdict"], "GO")
        json.dumps(report)  # must be JSON-serialisable

    @mock_apis
    def test_report_by_place(self, *_):
        report = dashboard.build_site_report(place="Cebu City")
        self.assertEqual(report["location_label"], "Cebu City, Central Visayas, Philippines")


class CliTests(unittest.TestCase):

    @mock_apis
    def test_cli_prints_report_and_saves_json(self, *_):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.json")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli.main(["--ip", "8.8.8.8", "--json", path])
            self.assertEqual(code, 0)
            self.assertIn("PROVISIONING READINESS", buf.getvalue())
            self.assertIn("Mountain View", buf.getvalue())
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["location"]["ip"], "8.8.8.8")

    def test_cli_input_error_exit_code(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--ip", "10.0.0.1"]), 2)

    @mock.patch.object(cli, "build_site_report", side_effect=ApiError("x", "down"))
    def test_cli_api_error_exit_code(self, _):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--place", "Manila"]), 1)

    def test_ip_and_place_are_mutually_exclusive(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["--ip", "8.8.8.8", "--place", "Manila"])


class WebTests(unittest.TestCase):

    def setUp(self):
        self.client = create_app().test_client()

    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "ok")

    def test_index_form_only(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Check site", resp.data)

    @mock_apis
    def test_index_with_place(self, *_):
        resp = self.client.get("/?place=Cebu+City")
        self.assertIn(b"Provisioning readiness", resp.data)
        self.assertIn(b"Cebu City", resp.data)

    @mock_apis
    def test_api_endpoint(self, *_):
        resp = self.client.get("/api/site?ip=8.8.8.8")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["assessment"]["verdict"], "GO")

    def test_api_bad_input_returns_400(self):
        resp = self.client.get("/api/site?ip=192.168.1.1")
        self.assertEqual(resp.status_code, 400)

    @mock.patch("site_dashboard.web.build_site_report", side_effect=ApiError("x", "down"))
    def test_api_upstream_failure_returns_502(self, _):
        resp = self.client.get("/api/site?place=Manila")
        self.assertEqual(resp.status_code, 502)


if __name__ == "__main__":
    unittest.main()
