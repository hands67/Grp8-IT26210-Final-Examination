"""Command-line interface.

Examples:
    python -m site_dashboard                      # this machine's public IP
    python -m site_dashboard --ip 8.8.8.8
    python -m site_dashboard --place "Cebu City" --days 5
    python -m site_dashboard --ip 1.1.1.1 --json report.json
    python -m site_dashboard --web                # start the web dashboard
"""

import argparse
import json
import sys

from site_dashboard import __version__
from site_dashboard.api_client import ApiError
from site_dashboard.dashboard import build_site_report

ICONS = {"GO": "[ GO ]", "CAUTION": "[CAUTION]", "NO-GO": "[NO-GO]"}


def format_report(report):
    """Render a site report dict as human-readable text."""
    loc = report["location"]
    cur = report["weather"]["current"]
    a = report["assessment"]
    line = "=" * 64
    out = [
        line,
        "  SITE ENVIRONMENT STATUS DASHBOARD",
        line,
        f"  Site        : {report['location_label']}",
        f"  Coordinates : {loc['latitude']:.4f}, {loc['longitude']:.4f}",
        f"  Timezone    : {loc['timezone'] or report['weather']['timezone']}",
    ]
    if loc["ip"]:
        out += [f"  Public IP   : {loc['ip']}",
                f"  ISP / ASN   : {loc['isp'] or '-'} ({loc['asn'] or '-'})"]
    out += [
        f"  Data source : {loc['source']} + open-meteo",
        "-" * 64,
        f"  CURRENT CONDITIONS ({cur['time']})",
        f"    {cur['description']}, {cur['temperature_c']:.1f} C "
        f"(feels like {cur['feels_like_c']:.1f} C)",
        f"    Humidity {cur['humidity_pct']:.0f}%   Wind {cur['wind_speed_kmh']:.0f} km/h   "
        f"Gusts {cur['wind_gusts_kmh']:.0f} km/h   Precip {cur['precipitation_mm']:.1f} mm",
        "-" * 64,
        "  FORECAST",
        f"    {'Date':<11}{'Conditions':<24}{'Min/Max C':<12}{'Rain':<7}{'Gusts':>6}",
    ]
    for d in report["weather"]["daily"]:
        out.append(
            f"    {d['date']:<11}{d['description'][:23]:<24}"
            f"{d['temp_min_c']:>4.0f}/{d['temp_max_c']:<7.0f}"
            f"{d['precip_probability_pct']:>4.0f}%  {d['wind_gusts_max_kmh']:>4.0f}")
    out += ["-" * 64,
            f"  PROVISIONING READINESS: {ICONS.get(a['verdict'], a['verdict'])}"]
    for f in a["findings"]:
        out.append(f"    - {f['severity']:<8}{f['category']}: {f['message']}")
    out.append(line)
    return "\n".join(out)


def build_parser():
    p = argparse.ArgumentParser(
        prog="site_dashboard",
        description="Environment status for a network site, from its public IP or name.")
    target = p.add_mutually_exclusive_group()
    target.add_argument("--ip", help="public IPv4/IPv6 address of the site "
                                     "(default: this machine's public IP)")
    target.add_argument("--place", help="site/city name, e.g. 'Makati City'")
    p.add_argument("--days", type=int, default=3, help="forecast days, 1-7 (default 3)")
    p.add_argument("--json", metavar="FILE", help="also save the report as JSON")
    p.add_argument("--web", action="store_true", help="start the web dashboard")
    p.add_argument("--port", type=int, default=5000, help="web dashboard port")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.web:
        from site_dashboard.web import create_app
        create_app().run(host="127.0.0.1", port=args.port)
        return 0

    try:
        report = build_site_report(ip=args.ip, place=args.place, days=args.days)
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    except ApiError as exc:
        print(f"API error: {exc}", file=sys.stderr)
        return 1

    print(format_report(report))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
        print(f"Report saved to {args.json}")
    return 0
