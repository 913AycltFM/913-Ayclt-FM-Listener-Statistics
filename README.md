# 91.3 Ayclt FM Listener Statistics

A lightweight listener analytics dashboard for the four 91.3 Ayclt FM AzuraCast stations.

## Stations

- Main — `91.3_ayclt_fm`
- HD2 — `91.3_ayclt_fm_hd2`
- HD3 — `91.3_ayclt_fm_hd3`
- HD4 — `91.3_ayclt_fm_hd4`

## What it measures

The collector requests AzuraCast's public Now Playing API every five minutes and stores timestamped listener snapshots in `data/metrics.json`. The dashboard calculates daily peak concurrent listeners, average concurrent listeners, and listener observations from those samples.

**Metric definitions:** listener observations are the sum of sampled concurrent-listener counts; they are not unique people or a count of individual tune-ins. Average concurrent listeners is calculated from the samples collected that day. The API's `unique` field is displayed separately as the API-reported rolling unique count and is not presented as a calendar-day unique total.

## Setup

1. Enable GitHub Pages for this repository using **GitHub Actions** as the build/deployment source (Settings → Pages → Build and deployment → Source).
2. Ensure Actions are enabled (Settings → Actions → General).
3. Run **Collect listener statistics** once from the Actions tab, or wait for the scheduled run.
4. Open the published Pages URL.

The workflow runs every five minutes. GitHub Actions scheduled jobs can be delayed during busy periods, so sample intervals are not guaranteed to be exact. The first deployment may take a few minutes.

## API and privacy

The collector uses the public endpoints:

`https://radio.913aycltfm.com/api/nowplaying/{station_shortcode}`

No API key is stored in the repository. If a station is private or the server later requires authentication, configure credentials as GitHub Actions secrets and update the collector before use. Do not commit API tokens.

## Local preview

Run `python -m http.server 8080` from the repository root and visit `http://localhost:8080`.

## Data retention

The workflow keeps the most recent 90 days of samples in the JSON history file. Each successful run commits updated data to `main` and publishes the dashboard.
