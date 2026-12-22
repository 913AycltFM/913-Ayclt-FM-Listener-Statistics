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
    """Publish one privacy-preserving map record per active listener connection.

    IP addresses and user agents are used only indirectly by AzuraCast's GeoIP
    lookup. They are never copied into this repository. Coordinates, when
    supplied by AzuraCast, are rounded to one decimal place.
    """
    result = {
        "version": 2,
        "updated_at": timestamp,
        "source": "AzuraCast authenticated listeners API; per-connection approximate GeoIP",
        "status": "api_key_missing" if not API_KEY else "available",
        "listeners": [],
        "station_status": {},
    }
    if not API_KEY:
        return result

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
                if not isinstance(location, dict):
                    continue
                country = location.get("country")
                if not isinstance(country, str) or not country.strip():
                    continue
                # Support common GeoIP coordinate field names. Coordinates are
                # rounded before publication; raw IP/session identifiers are omitted.
                lat = location.get("latitude", location.get("lat"))
                lon = location.get("longitude", location.get("lon", location.get("lng")))
                try:
                    lat = round(float(lat), 1) if lat is not None else None
                    lon = round(float(lon), 1) if lon is not None else None
                    if lat is not None and not -90 <= lat <= 90: lat = None
                    if lon is not None and not -180 <= lon <= 180: lon = None
                except (TypeError, ValueError):
                    lat = lon = None
                result["listeners"].append({
                    "station": key,
                    "country": " ".join(country.split()),
                    "lat": lat,
                    "lon": lon,
                })
                located += 1
                any_location = True
            result["station_status"][key] = "ok" if located else "no_geolocated_listeners"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            result["station_status"][key] = "request_failed"
            print(f"WARNING geo {key}: {exc}", file=sys.stderr)

    station_statuses = result["station_status"].values()
    incomplete = any(value in {"request_failed", "station_id_unavailable"} for value in station_statuses)
    if any_location:
        result["status"] = "partial" if incomplete else "available"
    elif incomplete:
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
    print(f"GeoIP map status: {geo['status']}; listener records: {len(geo.get('listeners', []))}.")
    print(f"Saved {len(sample['stations'])} station records; retained {len(retained)} samples.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
