# 91.3 Ayclt FM Listener Statistics

A lightweight listener analytics dashboard for the four 91.3 Ayclt FM AzuraCast stations.

## Stations

- Main — `91.3_ayclt_fm`
- HD2 — `91.3_ayclt_fm_hd2`
- HD3 — `91.3_ayclt_fm_hd3`
- HD4 — `91.3_ayclt_fm_hd4`

## What it measures

The collector requests AzuraCast's public Now Playing API every five minutes and stores timestamped listener snapshots in `data/metrics.json`. The dashboard calculates daily peak concurrent listeners, average concurrent listeners, and listener observations from those samples. It also requests authenticated listener details and stores one privacy-reduced record per active listener connection in `data/geo.json`: station key, country code, and latitude/longitude rounded to one decimal place when AzuraCast supplies them.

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

The public Now Playing endpoint provides counts but not listener locations. The world map uses the authenticated `/api/station/{id}/listeners` endpoint and AzuraCast's GeoLite-derived location fields. It draws one marker for each returned active connection only when AzuraCast supplies valid latitude and longitude. Coordinates are rounded to one decimal place before being committed, so nearby connections may share a marker location; they are approximate IP-based estimates, not GPS or exact device positions. Connections without coordinates still contribute to country counts. The collector does not publish IP addresses, user agents, city names, or session/device identifiers. Configure `AZURACAST_API_KEY` as a GitHub Actions repository secret; the key must have permission to view listener details for each station. Install/enable the GeoLite IP database in AzuraCast for country locations to be populated. If the API key is missing, permissions are insufficient, or GeoLite data is unavailable, the dashboard displays the corresponding map status instead of inventing locations. Never commit API tokens.

## Local preview

Run `python -m http.server 8080` from the repository root and visit `http://localhost:8080`.

## Data retention

The workflow keeps up to the most recent 30 days of listener samples in the JSON history file. Older samples are removed during the next successful collection. Each successful run commits updated data to `main` and publishes the dashboard.

## Import older AzuraCast reports

A separate **Import AzuraCast historical reports** workflow can retrieve the historical chart report available from your AzuraCast installation:

1. Confirm the repository secret `AZURACAST_API_KEY` is set under Settings → Secrets and variables → Actions.
2. Open the repository's **Actions** tab.
3. Select **Import AzuraCast historical reports**.
4. Choose **Run workflow** on the `main` branch.

The importer resolves each station's AzuraCast station ID from its public Now Playing response, then requests the authenticated `/api/station/{id}/reports/overview/charts` report. It stores the original responses in `data/historical_reports.json` and never converts report aggregates into fabricated five-minute samples.

AzuraCast identifies these report endpoints as internal APIs, so availability and response formats can vary by installation/version. The first import is a compatibility check: review the workflow log for each station's response shape. The raw report data is preserved separately from the five-minute sample history. Reports can only provide data AzuraCast still retains; they cannot recreate historical snapshots that were never recorded.

