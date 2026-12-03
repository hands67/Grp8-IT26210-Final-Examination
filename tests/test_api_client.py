import unittest
from unittest import mock

import requests

from site_dashboard import api_client
from site_dashboard.api_client import ApiError, get_json


def fake_response(status=200, payload=None, text=""):
    resp = mock.Mock()
    resp.status_code = status
    resp.text = text
    if isinstance(payload, Exception):
        resp.json.side_effect = payload
    else:
        resp.json.return_value = payload
    return resp


@mock.patch.object(api_client.time, "sleep", lambda s: None)
class GetJsonTests(unittest.TestCase):

    def test_rejects_plain_http(self):
        with self.assertRaises(ApiError) as ctx:
            get_json("svc", "http://example.com/data")
        self.assertIn("non-HTTPS", str(ctx.exception))

    def test_returns_parsed_json_and_sends_headers(self):
        session = mock.Mock()
        session.get.return_value = fake_response(payload={"ok": True})
        self.assertEqual(get_json("svc", "https://x.test", params={"a": 1}, session=session),
                         {"ok": True})
        _, kwargs = session.get.call_args
        self.assertEqual(kwargs["params"], {"a": 1})
        self.assertIn("User-Agent", kwargs["headers"])
        self.assertEqual(kwargs["timeout"], api_client.DEFAULT_TIMEOUT)

    def test_retries_on_503_then_succeeds(self):
        session = mock.Mock()
        session.get.side_effect = [fake_response(503), fake_response(payload={"ok": 1})]
        self.assertEqual(get_json("svc", "https://x.test", session=session), {"ok": 1})
        self.assertEqual(session.get.call_count, 2)

    def test_gives_up_after_retries(self):
        session = mock.Mock()
        session.get.return_value = fake_response(429)
        with self.assertRaises(ApiError) as ctx:
            get_json("svc", "https://x.test", retries=2, session=session)
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertEqual(session.get.call_count, 3)

    def test_client_error_not_retried(self):
        session = mock.Mock()
        session.get.return_value = fake_response(404, text="not found")
        with self.assertRaises(ApiError):
            get_json("svc", "https://x.test", session=session)
        self.assertEqual(session.get.call_count, 1)

    def test_timeout_raises_api_error(self):
        session = mock.Mock()
        session.get.side_effect = requests.exceptions.Timeout()
        with self.assertRaises(ApiError) as ctx:
            get_json("svc", "https://x.test", retries=1, session=session)
        self.assertIn("timed out", str(ctx.exception))

    def test_ssl_error_is_not_retried(self):
        session = mock.Mock()
        session.get.side_effect = requests.exceptions.SSLError("bad cert")
        with self.assertRaises(ApiError) as ctx:
            get_json("svc", "https://x.test", session=session)
        self.assertIn("TLS/SSL", str(ctx.exception))
        self.assertEqual(session.get.call_count, 1)

    def test_invalid_json(self):
        session = mock.Mock()
        session.get.return_value = fake_response(payload=ValueError("bad"))
        with self.assertRaises(ApiError) as ctx:
            get_json("svc", "https://x.test", session=session)
        self.assertIn("not valid JSON", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
