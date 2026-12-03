import unittest
from unittest import mock

from site_dashboard import geocoding, geolocation
from site_dashboard.api_client import ApiError
from tests import fixtures


class ValidateIpTests(unittest.TestCase):

    def test_empty_means_own_ip(self):
        self.assertEqual(geolocation.validate_ip(""), "")
        self.assertEqual(geolocation.validate_ip(None), "")

    def test_public_ipv4_and_ipv6(self):
        self.assertEqual(geolocation.validate_ip(" 8.8.8.8 "), "8.8.8.8")
        self.assertEqual(geolocation.validate_ip("2001:4860:4860::8888"), "2001:4860:4860::8888")

    def test_rejects_malformed(self):
        for bad in ("999.1.1.1", "abc", "10.0.0"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                geolocation.validate_ip(bad)

    def test_rejects_private_and_loopback(self):
        for bad in ("192.168.1.1", "10.0.0.5", "127.0.0.1", "172.16.0.1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                geolocation.validate_ip(bad)


class ParserTests(unittest.TestCase):

    def test_parse_ipapi(self):
        loc = geolocation.parse_ipapi(fixtures.IPAPI_OK)
        self.assertEqual(loc.city, "Mountain View")
        self.assertEqual(loc.asn, "AS15169")
        self.assertAlmostEqual(loc.latitude, 37.42301)
        self.assertEqual(loc.label, "Mountain View, California, United States")

    def test_parse_ipapi_error_payload(self):
        with self.assertRaises(ApiError):
            geolocation.parse_ipapi(fixtures.IPAPI_RATE_LIMITED)

    def test_parse_ipapi_missing_coordinates(self):
        with self.assertRaises(ApiError):
            geolocation.parse_ipapi({"ip": "8.8.8.8"})

    def test_parse_ipwhois(self):
        loc = geolocation.parse_ipwhois(fixtures.IPWHOIS_OK)
        self.assertEqual(loc.country, "Australia")
        self.assertEqual(loc.asn, "AS13335")
        self.assertEqual(loc.isp, "Cloudflare, Inc.")
        self.assertEqual(loc.timezone, "Australia/Sydney")

    def test_parse_ipwhois_failure(self):
        with self.assertRaises(ApiError):
            geolocation.parse_ipwhois(fixtures.IPWHOIS_FAIL)

    def test_parse_geocoding(self):
        loc = geocoding.parse_geocoding(fixtures.GEOCODING_OK, "Cebu")
        self.assertEqual(loc.city, "Cebu City")
        self.assertEqual(loc.region, "Central Visayas")
        self.assertEqual(loc.ip, "")

    def test_parse_geocoding_no_results(self):
        with self.assertRaises(ApiError):
            geocoding.parse_geocoding(fixtures.GEOCODING_EMPTY, "Atlantis")


class LocateIpTests(unittest.TestCase):

    @mock.patch.object(geolocation, "get_json", return_value=fixtures.IPAPI_OK)
    def test_primary_provider_used(self, get_json):
        loc = geolocation.locate_ip("8.8.8.8")
        self.assertEqual(loc.source, "ipapi.co")
        get_json.assert_called_once_with("ipapi.co", "https://ipapi.co/8.8.8.8/json/")

    @mock.patch.object(geolocation, "get_json", return_value=fixtures.IPAPI_OK)
    def test_own_ip_url(self, get_json):
        geolocation.locate_ip("")
        get_json.assert_called_once_with("ipapi.co", "https://ipapi.co/json/")

    @mock.patch.object(geolocation, "get_json")
    def test_falls_back_to_ipwhois(self, get_json):
        get_json.side_effect = [ApiError("ipapi.co", "HTTP 429"), fixtures.IPWHOIS_OK]
        loc = geolocation.locate_ip("1.1.1.1")
        self.assertEqual(loc.source, "ipwho.is")
        self.assertEqual(get_json.call_count, 2)

    @mock.patch.object(geolocation, "get_json")
    def test_all_providers_fail(self, get_json):
        get_json.side_effect = [fixtures.IPAPI_RATE_LIMITED, fixtures.IPWHOIS_FAIL]
        with self.assertRaises(ApiError) as ctx:
            geolocation.locate_ip("1.1.1.1")
        self.assertIn("All providers failed", str(ctx.exception))

    @mock.patch.object(geolocation, "get_json")
    def test_private_ip_never_calls_api(self, get_json):
        with self.assertRaises(ValueError):
            geolocation.locate_ip("192.168.0.1")
        get_json.assert_not_called()


class LocatePlaceTests(unittest.TestCase):

    def test_blank_name_rejected(self):
        with self.assertRaises(ValueError):
            geocoding.locate_place("  ")

    @mock.patch.object(geocoding, "get_json", return_value=fixtures.GEOCODING_OK)
    def test_sends_query(self, get_json):
        geocoding.locate_place("Cebu City")
        args, kwargs = get_json.call_args
        self.assertEqual(kwargs["params"]["name"], "Cebu City")
        self.assertTrue(args[1].startswith("https://"))


if __name__ == "__main__":
    unittest.main()
