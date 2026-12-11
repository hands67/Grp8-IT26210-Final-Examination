"""Shared HTTPS client used by every external API integration.

Centralising the HTTP logic means every API call gets the same:
  * HTTPS-only enforcement (plain http:// URLs are rejected)
  * TLS certificate verification (requests verifies by default; we never disable it)
  * request timeout
  * retry with back-off on transient failures (timeouts, 429, 5xx)
  * consistent error type (ApiError) for the rest of the app to handle
"""

import time

import requests

from site_dashboard import __version__

DEFAULT_TIMEOUT = 10  # seconds
DEFAULT_RETRIES = 2
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
USER_AGENT = f"site-env-dashboard/{__version__}"


class ApiError(Exception):
    """Raised when an external API cannot return usable data."""

    def __init__(self, service, message, status_code=None):
        self.service = service
        self.status_code = status_code
        super().__init__(f"[{service}] {message}")


def get_json(service, url, params=None, timeout=DEFAULT_TIMEOUT,
             retries=DEFAULT_RETRIES, session=None):
    """Perform a GET request over HTTPS and return the parsed JSON body.

    :param service: human-readable API name, used in error messages
    :param url: absolute https:// URL
    :param params: optional dict of query-string parameters
    :raises ApiError: on non-HTTPS URL, network failure, bad status, or invalid JSON
    """
    if not url.lower().startswith("https://"):
        raise ApiError(service, f"Refusing insecure (non-HTTPS) URL: {url}")

    http = session or requests
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    last_error = None

    for attempt in range(retries + 1):
        try:
            response = http.get(url, params=params, headers=headers, timeout=timeout)
        except requests.exceptions.Timeout:
            last_error = ApiError(service, f"Request timed out after {timeout}s")
        except requests.exceptions.SSLError as exc:
            # Never retry or downgrade on certificate problems.
            raise ApiError(service, f"TLS/SSL verification failed: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            last_error = ApiError(service, f"Network error: {exc}")
        else:
            if response.status_code in RETRY_STATUS_CODES:
                last_error = ApiError(
                    service, f"HTTP {response.status_code} from server",
                    status_code=response.status_code)
            elif response.status_code != 200:
                raise ApiError(service, f"HTTP {response.status_code}: {response.text[:200]}",
                               status_code=response.status_code)
            else:
                try:
                    return response.json()
                except ValueError as exc:
                    raise ApiError(service, "Response was not valid JSON") from exc

        if attempt < retries:
            time.sleep(0.5 * (2 ** attempt))  # 0.5s, 1s, 2s ...
         

    raise last_error
