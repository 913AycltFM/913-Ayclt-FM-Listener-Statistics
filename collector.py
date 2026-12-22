#!/usr/bin/env python3
"""Collect public AzuraCast listener snapshots and private aggregate GeoIP data."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_URL = os.getenv("AZURACAST_BASE_URL", "https://radio.913aycltfm.com").rstrip("/")
STATIONS = {
    "main": {"name": "91.3 Ayclt FM", "shortcode": "91.3_ayclt_fm"},
    "hd2": {"name": "91.3 Ayclt FM HD2", "shortcode": "91.3_ayclt_fm_hd2"},
    "hd3": {"name": "91.3 Ayclt FM HD3", "shortcode": "91.3_ayclt_fm_hd3"},
    "hd4": {"name": "91.3 Ayclt FM HD4", "shortcode": "91.3_ayclt_fm_hd4"},
}
DATA_FILE = Path("data/metrics.json")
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
    for key, config in STATIONS.items():
        try:
            sample["stations"][key] = fetch_station(key, config)
            print(f"{key}: {sample['stations'][key]['current']} current listeners")
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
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

    print(f"Saved {len(sample['stations'])} station records; retained {len(retained)} samples.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
