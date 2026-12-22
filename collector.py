#!/usr/bin/env python3
"""Collect public AzuraCast listener snapshots and private aggregate GeoIP data."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_URL = os.getenv("AZURACAST_BASE_URL", "https://radio.913aycltfm.com").rstrip("/")
API_KEY = os.getenv("AZURACAST_API_KEY", "").strip()
STATIONS = {
    "main": {"name": "91.3 Ayclt FM", "shortcode": "91.3_ayclt_fm"},
    "hd2": {"name": "91.3 Ayclt FM HD2", "shortcode": "91.3_ayclt_fm_hd2"},
    "hd3": {"name": "91.3 Ayclt FM HD3", "shortcode": "91.3_ayclt_fm_hd3"},
    "hd4": {"name": "91.3 Ayclt FM HD4", "shortcode": "91.3_ayclt_fm_hd4"},
}
DATA_FILE = Path("data/metrics.json")
GEO_FILE = Path("data/geo.json")
RETENTION_DAYS = 30


def request_json(url: str, authenticated: bool = False):
    headers = {"User-Agent": "AycltFM-Listener-Statistics/1.0", "Accept": "application/json"}
    if authenticated and API_KEY:
        headers["Authorization"] = "Bearer " + API_KEY
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_station(key: str, config: dict) -> dict:
    url = f"{BASE_URL}/api/nowplaying/{urllib.parse.quote(config['shortcode'], safe='')}"
    payload = request_json(url)
    listeners = payload.get("listeners") or {}
    station = payload.get("station") or {}
    return {
        "station": key,
        "station_id": station.get("id"),
        "name": config["name"],
        "current": max(0, int(listeners.get("current") or 0)),
        "unique": max(0, int(listeners.get("unique") or 0)),
        "total": max(0, int(listeners.get("total") or 0)),
        "source": "azuracast",
    }


def fetch_geo_data(station_records: dict, timestamp: str) -> dict:
    """Read authenticated listener details, then persist country aggregates only.

    Raw IP addresses, user agents, city names and precise coordinates are never
    written to the repository or exposed to the public dashboard.
    """
    result = {
        "version": 1,
        "updated_at": timestamp,
        "source": "AzuraCast authenticated listeners API; country-level aggregates",
        "status": "api_key_missing" if not API_KEY else "available",
        "countries": [],
        "station_status": {},
    }
    if not API_KEY:
        return result

    totals = defaultdict(int)
    by_station = {key: defaultdict(int) for key in STATIONS}
    any_location = False

    for key, record in station_records.items():
        station_id = record.get("station_id")
        if station_id is None:
            result["station_status"][key] = "station_id_unavailable"
            continue
        endpoint = f"{BASE_URL}/api/station/{urllib.parse.quote(str(station_id), safe='')}/listeners"
        try:
            payload = request_json(endpoint, authenticated=True)
            if isinstance(payload, list):
                listeners = payload
            elif isinstance(payload, dict):
                listeners = payload.get("listeners") or payload.get("data") or []
            else:
                listeners = []
            located = 0
            for listener in listeners:
                if not isinstance(listener, dict):
                    continue
                location = listener.get("location") or {}
                country = location.get("country") if isinstance(location, dict) else None
                if not isinstance(country, str) or not country.strip():
                    continue
                country = " ".join(country.split())
                by_station[key][country] += 1
                totals[country] += 1
                located += 1
                any_location = True
            result["station_status"][key] = "ok" if located else "no_geolocated_listeners"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            result["station_status"][key] = "request_failed"
            print(f"WARNING geo {key}: {exc}", file=sys.stderr)

    result["countries"] = [
        {
            "country": country,
            "count": count,
            "stations": {key: by_station[key].get(country, 0) for key in STATIONS},
        }
        for country, count in sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    ]
    if any_location:
        result["status"] = "available"
    elif any(value == "request_failed" for value in result["station_status"].values()):
        result["status"] = "request_failed"
    else:
        result["status"] = "no_location_data"
    return result


def main() -> int:
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        history = json.loads(DATA_FILE.read_text(encoding="utf-8")) if DATA_FILE.exists() else {"version": 1, "samples": []}
    except (json.JSONDecodeError, OSError) as exc:
        print(f"Could not read history: {exc}", file=sys.stderr)
        return 1

    sample = {"timestamp": timestamp, "stations": {}}
    failures = []
    for key, config in STATIONS.items():
        try:
            sample["stations"][key] = fetch_station(key, config)
            print(f"{key}: {sample['stations'][key]['current']} current listeners")
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            failures.append(f"{key}: {exc}")
            print(f"WARNING {key}: {exc}", file=sys.stderr)

    if not sample["stations"]:
        print("No station data was collected; leaving history unchanged.", file=sys.stderr)
        return 1

    history.setdefault("version", 1)
    history.setdefault("samples", [])
    history["stations"] = STATIONS
    history["samples"].append(sample)
    cutoff = now - timedelta(days=RETENTION_DAYS)
    retained = []
    for item in history["samples"]:
        try:
            item_time = datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00"))
            if item_time >= cutoff:
                retained.append(item)
        except (KeyError, ValueError, TypeError):
            continue
    history["samples"] = retained
    history["last_updated"] = timestamp
    DATA_FILE.write_text(json.dumps(history, indent=2) + "\n", encoding="utf-8")

    geo = fetch_geo_data(sample["stations"], timestamp)
    GEO_FILE.write_text(json.dumps(geo, indent=2) + "\n", encoding="utf-8")
    print(f"GeoIP map status: {geo['status']}; countries: {len(geo['countries'])}.")
    print(f"Saved {len(sample['stations'])} station records; retained {len(retained)} samples.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
