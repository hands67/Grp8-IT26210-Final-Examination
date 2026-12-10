# Multi-API Environment Status Dashboard

> IT26210 (DEVASC) Final Project. A Python application that combines several HTTPS REST APIs so network engineers can check a physical site's environment **before provisioning** equipment there.

Give it a site's **public IP address** or **city name**. The dashboard returns:

- **Where the site is**: city, region, country, coordinates, timezone, ISP and ASN
- **Current weather**: temperature, humidity, wind and gusts, precipitation
- **A 1–7 day forecast**: rain chance, max gusts, sunrise and sunset (work-window planning)
- **A provisioning readiness verdict**: `GO`, `CAUTION` or `NO-GO`, plus specific advice (e.g. _"Gusts up to 65 km/h: unsafe for antenna alignment"_)

The dashboard runs as a **CLI** and as a **web dashboard**. Both use the same core code and also expose a JSON REST endpoint.

---

## APIs integrated

| API                                                                  | Purpose                             | Endpoint                                         | Auth             |
| -------------------------------------------------------------------- | ----------------------------------- | ------------------------------------------------ | ---------------- |
| [ipapi.co](https://ipapi.co/api/)                                    | IP → location, ISP, ASN (primary)   | `https://ipapi.co/{ip}/json/`                    | none (free tier) |
| [ipwho.is](https://ipwho.is/)                                        | IP geolocation (automatic fallback) | `https://ipwho.is/{ip}`                          | none             |
| [Open-Meteo Forecast](https://open-meteo.com/en/docs)                | Current weather and daily forecast  | `https://api.open-meteo.com/v1/forecast`         | none             |
| [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api) | City/site name → coordinates        | `https://geocoding-api.open-meteo.com/v1/search` | none             |

None of these APIs needs a key, so the project runs right after cloning and no secrets end up in the repository.

## Architecture

```
            +--------------------+        +----------------------+
 Engineer ->|  CLI (cli.py)      |        |  Web GUI (web.py)    |<- Browser
            +---------+----------+        +----------+-----------+
                      \                             /
                       v                           v
                  +-------------------------------------+
                  |   dashboard.build_site_report()     |
                  +----+-------------+--------------+---+
                       |             |              |
              geolocation.py   geocoding.py    weather.py ---> assessment.py
              (ipapi.co ->     (Open-Meteo     (Open-Meteo     (GO / CAUTION /
               ipwho.is)        Geocoding)      Forecast)        NO-GO rules)
                       \             |              /
                        v            v             v
                  +-------------------------------------+
                  | api_client.get_json()               |
                  | HTTPS-only · TLS verify · timeout   |
                  | retry/back-off · JSON validation    |
                  +-------------------------------------+
```

## Project structure

```
site_dashboard/
  __init__.py        version
  __main__.py        `python -m site_dashboard` entry point
  api_client.py      shared secure HTTPS/JSON client (retries, timeouts, errors)
  geolocation.py     ipapi.co + ipwho.is fallback, IP validation
  geocoding.py       Open-Meteo geocoding (place name lookup)
  weather.py         Open-Meteo forecast + WMO weather-code decoding
  assessment.py      provisioning-readiness rules engine
  dashboard.py       orchestrates all APIs into one report
  cli.py             command-line interface
  web.py             Flask web dashboard + /api/site JSON endpoint
  templates/index.html
tests/               53 unit tests (all HTTP mocked; run offline)
Jenkinsfile          CI/CD pipeline: lint -> test -> coverage -> smoke test -> package
```

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/<your-org>/<your-repo>.git
cd <your-repo>
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

### CLI

```bash
python -m site_dashboard                          # this machine's public IP
python -m site_dashboard --ip 8.8.8.8             # a site's public (WAN) IP
python -m site_dashboard --place "Cebu City" --days 5
python -m site_dashboard --ip 1.1.1.1 --json report.json   # also save JSON
python -m site_dashboard --help
```

Exit codes: `0` success · `1` API failure · `2` invalid input (e.g. a private IP such as `192.168.1.1`).

Sample output:

```
================================================================
  SITE ENVIRONMENT STATUS DASHBOARD
================================================================
  Site        : Cebu City, Central Visayas, Philippines
  Coordinates : 10.3167, 123.8907
  Timezone    : Asia/Manila
  Data source : open-meteo-geocoding + open-meteo
----------------------------------------------------------------
  CURRENT CONDITIONS (2026-12-03T13:30)
    Moderate drizzle, 27.8 C (feels like 31.4 C)
    Humidity 82%   Wind 19 km/h   Gusts 43 km/h   Precip 0.2 mm
----------------------------------------------------------------
  PROVISIONING READINESS: [NO-GO]
    - CAUTION Wind: Gusts up to 45 km/h; secure equipment and re-verify ...
    - NO-GO   Rain: 98% chance of rain (12.1 mm); postpone outdoor fiber ...
================================================================
```

### Web dashboard

```bash
python -m site_dashboard --web            # http://127.0.0.1:5000
```

| Route                                           | Description                                                     |
| ----------------------------------------------- | --------------------------------------------------------------- |
| `GET /`                                         | Dashboard form                                                  |
| `GET /?ip=8.8.8.8` / `GET /?place=Davao&days=5` | Dashboard for a site                                            |
| `GET /api/site?ip=…` or `?place=…`              | Same report as JSON (400 on bad input, 502 on upstream failure) |
| `GET /health`                                   | Liveness check (used by the Jenkins smoke test)                 |

## Readiness rules

| Condition                                         | Threshold             | Severity        |
| ------------------------------------------------- | --------------------- | --------------- |
| Thunderstorm now or forecast today (WMO 95/96/99) | any                   | NO-GO           |
| Wind gusts                                        | ≥ 60 km/h / ≥ 40 km/h | NO-GO / CAUTION |
| Rain probability today                            | ≥ 80 % / ≥ 50 %       | NO-GO / CAUTION |
| Temperature                                       | ≥ 35 °C or ≤ 0 °C     | CAUTION         |
| Relative humidity                                 | ≥ 85 %                | CAUTION         |

The overall verdict is the most severe finding. The thresholds are constants in `site_dashboard/assessment.py`.

## Security

- **HTTPS only**: `api_client.get_json` refuses any non-`https://` URL.
- **TLS certificates are always verified**, and an SSL error is never retried or downgraded.
- **Timeouts (10 s) and bounded retries** with exponential back-off on 429/5xx responses.
- **Input validation**: IPs are checked with `ipaddress`, and private, loopback or reserved addresses are rejected before any API call is made.
- **Defensive JSON parsing**: every provider's response is normalised, and malformed responses raise a clear `ApiError` instead of crashing.
- No API keys or secrets are needed or stored.

## Testing

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -t . -v      # 53 tests
coverage run -m unittest discover -s tests -t . && coverage report -m
flake8 site_dashboard tests
```

The tests use `unittest.mock`, so they never touch the network. They cover HTTPS enforcement, retries, SSL failures, provider fallback, parsing, every readiness rule, the CLI exit codes and the web routes. Current coverage is about 96 %.

## CI/CD (Jenkins)

The `Jenkinsfile` defines a declarative pipeline that runs on every push to GitHub (via the GitHub webhook, with SCM polling as a fallback):

1. **Checkout** the commit
2. **Set up Python**: a fresh venv with the dependencies installed
3. **Lint** with flake8
4. **Unit tests** with coverage. The build fails if coverage drops below 85 %.
5. **Smoke test**: starts the web app and checks `/health`
6. **Package** (main branch only): archives a `.tar.gz` build artifact

Setup: create a _Pipeline_ job → _Pipeline script from SCM_ → Git → the repository URL → script path `Jenkinsfile`. Then add a GitHub webhook pointing to `http://<jenkins-host>:8080/github-webhook/`.

## Limitations

- Geolocation by IP is approximate (city level). For an exact location, look the site up by name.
- Free API tiers apply rate limits (ipapi.co allows about 1,000 requests/day). ipwho.is is used as an automatic fallback.
- Weather data only. The app does not connect to network devices; NETCONF/RESTCONF integration is on the backlog.
- The web server is Flask's development server and is meant for lab or demo use.

## Team

| Member               | Role                                           |
| -------------------- | ---------------------------------------------- |
| Hans Andrew Luceni   | Scrum Leader, Recorder & Lead Python Developer |
| Sean Dadri Fernandez | API Integration Specialist                     |
| Timothy Panol        | QA, CI/CD & Web UI Engineer                    |

## License

MIT. Built for educational purposes.





