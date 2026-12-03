"""Flask web dashboard (GUI) and JSON REST endpoint.

Routes:
    GET /                         HTML form + dashboard
    GET /?ip=8.8.8.8              dashboard for an IP
    GET /?place=Davao             dashboard for a place name
    GET /api/site?ip=...|place=   same data as JSON
    GET /health                   liveness check (used by Jenkins smoke test)
"""

from flask import Flask, jsonify, render_template, request

from site_dashboard import __version__
from site_dashboard.api_client import ApiError
from site_dashboard.dashboard import build_site_report


def _read_query():
    ip = (request.args.get("ip") or "").strip() or None
    place = (request.args.get("place") or "").strip() or None
    try:
        days = int(request.args.get("days", 3))
    except ValueError:
        days = 3
    return ip, place, days


def create_app():
    app = Flask(__name__)

    @app.get("/")
    def index():
        ip, place, days = _read_query()
        report, error = None, None
        if ip or place or request.args.get("self"):
            try:
                report = build_site_report(ip=ip, place=place, days=days)
            except (ValueError, ApiError) as exc:
                error = str(exc)
        return render_template("index.html", report=report, error=error,
                               ip=ip or "", place=place or "", days=days,
                               version=__version__)

    @app.get("/api/site")
    def api_site():
        ip, place, days = _read_query()
        try:
            return jsonify(build_site_report(ip=ip, place=place, days=days))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except ApiError as exc:
            return jsonify({"error": str(exc)}), 502

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "version": __version__})

    return app
