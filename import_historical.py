#!/usr/bin/env python3
"""Import historical station overview reports without fabricating samples.

The reports endpoint is an internal station-service API. Preserve its response as
reported so the dashboard can normalize the exact schema returned by this
installation in a later step.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = os.getenv("AZURACAST_BASE_URL", "https://radio.913aycltfm.com").rstrip("/")
API_KEY = os.getenv("AZURACAST_API_KEY", "").strip()
START = os.getenv("HISTORY_START", "2018-12-26T00:00:00-06:00")
OUTPUT = Path("data/historical_reports.json")
STATIONS = {
    "main": "91.3_ayclt_fm",
    "hd2": "91.3_ayclt_fm_hd2",
    "hd3": "91.3_ayclt_fm_hd3",
    "hd4": "91.3_ayclt_fm_hd4",
}


def get_json(path: str, params: dict | None = None, authenticated: bool = False):
    url = BASE_URL + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": "AycltFM-Listener-Statistics/1.0"}
    if authenticated:
        headers["Authorization"] = "Bearer " + API_KEY
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def station_id(shortcode: str) -> str:
    payload = get_json(f"/api/nowplaying/{urllib.parse.quote(shortcode, safe='')}")
    station = payload.get("station") or {}
    value = station.get("id")
    if value is None:
        raise ValueError(f"Now Playing response did not include a station ID for {shortcode}")
    return str(value)


def main() -> int:
    if not API_KEY:
        print("The station API key is not configured; add the configured key as a GitHub Actions secret.", file=sys.stderr)
        return 2

    end = datetime.now(timezone.utc).isoformat(timespec="seconds")
    imported_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    result = {
        "version": 2,
        "source": "Station statistics reports",
        "classification": "Historical station report response; not five-minute listener samples",
        "requested_range": {"start": START, "end": end},
        "imported_at": imported_at,
        "stations": {},
        "errors": {},
    }

    for key, shortcode in STATIONS.items():
        try:
            sid = station_id(shortcode)
            station_reports = {}
            report_endpoints = {
                "charts": "charts",
                "best-and-worst": "best-and-worst",
                "by-listening-time": "by-listening-time",
                "by-stream": "by-stream",
                "by-client": "by-client",
                "by-browser": "by-browser",
                "by-country": "by-country",
            }
            for report_name, endpoint in report_endpoints.items():
                try:
                    station_reports[report_name] = get_json(
                        f"/api/station/{urllib.parse.quote(sid, safe='')}/reports/overview/{endpoint}",
                        {"start": START, "end": end, **({"type": "average"} if endpoint == "charts" else {})},
                        authenticated=True,
                    )
                    print(f"{key}: {report_name} report retrieved")
                except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as report_exc:
                    detail = str(report_exc)
                    if isinstance(report_exc, urllib.error.HTTPError):
                        try:
                            detail += " — " + report_exc.read(1000).decode("utf-8", "replace")
                        except Exception:
                            pass
                    result.setdefault("report_errors", {}).setdefault(key, {})[report_name] = detail
                    print(f"WARNING {key} {report_name}: {detail}", file=sys.stderr)

            result["stations"][key] = {
                "shortcode": shortcode,
                "station_id": sid,
                "reports": station_reports,
                "response": station_reports.get("charts", {}),
            }
            print(f"{key}: retrieved {len(station_reports)} report categories")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            detail = str(exc)
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    detail += " — " + exc.read(1000).decode("utf-8", "replace")
                except Exception:
                    pass
            result["errors"][key] = detail
            print(f"WARNING {key}: {detail}", file=sys.stderr)

    if not result["stations"]:
        print("No historical reports were retrieved; no output file written.", file=sys.stderr)
        return 1

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Saved raw historical reports for {len(result['stations'])} of {len(STATIONS)} stations to {OUTPUT}.")
    if result["errors"]:
        print("Some stations failed; see the per-station warnings above.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
