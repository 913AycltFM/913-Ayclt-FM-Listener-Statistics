# 91.3 Ayclt FM Listener Statistics

A lightweight, responsive listener analytics dashboard for the four 91.3 Ayclt FM stations.

**Live dashboard:** https://913aycltfm.github.io/913-ayclt-fm-listener-statistics/

## Stations monitored

| Station | Station shortcode |
| --- | --- |
| Main | `91.3_ayclt_fm` |
| HD2 | `91.3_ayclt_fm_hd2` |
| HD3 | `91.3_ayclt_fm_hd3` |
| HD4 | `91.3_ayclt_fm_hd4` |

## Dashboard features

- Live listener counts for each station and a combined total.
- Live count refreshes in the browser every second.
- Listener activity chart with mouse and touch tooltips.
- Today, 7-day, and 30-day chart ranges.
- Daily station report with current listeners, peak, average, observations, and reported unique value.
- Station Statistics reports: Best & Worst, Listeners By Time Period, Listening Time, Streams, Clients, Browsers, and Countries.
- Per-station report views for Main, HD2, HD3, and HD4, sourced from authenticated station report endpoints.
- Station artwork and 91.3 Ayclt FM site icon.
- Responsive layout for desktop, tablet, and mobile.
- Central Time (America/Chicago) day boundaries for daily statistics.

## How data is collected

The browser reads current listener counts from the public station Now Playing endpoints:

`https://radio.913aycltfm.com/api/nowplaying/{station_shortcode}`

GitHub Actions runs the collector once per minute and saves timestamped snapshots in `data/metrics.json`. The browser's one-second refresh is independent of the collector: it reads live counts directly from the station service, while historical charts and daily metrics use the saved snapshots and imported historical station reports.

GitHub's scheduled workflows can be delayed during busy periods. A one-minute schedule is therefore a target interval, not a guarantee of exact timing. The live dashboard can still refresh every second when the station service is reachable.

## Metric definitions

- **Live listeners:** current concurrent listener connections reported by the station service.
- **Peak today:** highest combined concurrent-listener sample recorded for the selected day.
- **Daily average:** arithmetic mean of the collected concurrent-listener samples.
- **Listener observations:** sum of listener counts across collected samples. This is not a count of unique people or individual tune-ins.
- **API unique:** the rolling unique count returned by the station service. It is not interpreted as a calendar-day unique listener count.

Historical sample metrics reflect the snapshots that were successfully collected. Missing samples are not fabricated or interpolated.

## GitHub Pages setup

1. Open the repository's **Settings → Pages**.
2. Set **Build and deployment → Source** to **GitHub Actions**.
3. Ensure GitHub Actions are enabled under **Settings → Actions → General**.
4. Run **Collect listener statistics** from the **Actions** tab, or wait for the scheduled run.
5. Open the dashboard link above after the Pages deployment completes.

The collection workflow also deploys the static dashboard. Updates to the dashboard or collector on `main` trigger a deployment through the workflow.

## Import historical station reports

The separate **Import historical station reports** workflow can retrieve historical overview/chart data still retained by the station server.

1. Add a station API token as the repository Actions secret `AZURACAST_API_KEY`. The token must have permission to access the station report endpoints.
2. Open the repository's **Actions** tab.
3. Select **Import historical station reports**.
4. Choose **Run workflow** on the `main` branch.

The importer resolves each station ID from its public Now Playing response and requests the authenticated station statistics endpoints: `charts`, `best-and-worst`, `by-listening-time`, `by-stream`, `by-client`, `by-browser`, and `by-country` under `/api/station/{station_id}/reports/overview/`. Raw responses are saved to `data/historical_reports.json`, with endpoint-specific errors recorded separately. Client, browser, and country reports require Full Analytics. They are aggregate reports; this project does not store listener IP addresses, device identifiers, user agents, or individual listener locations. Reports are kept separate from collected snapshots and are not converted into invented one-minute samples. Station report endpoints are internal APIs, so availability and response formats can vary by installation/version. Reports can only provide data the station server still retains.

## Privacy and security

The live public Now Playing API provides aggregate counts. This project does not request, collect, or publish listener IP addresses, GPS coordinates, device identifiers, user agents, or individual listener locations. The former map/location collection has been removed.

The optional historical-report importer uses `AZURACAST_API_KEY` only as a GitHub Actions secret. Never commit API tokens to the repository. The regular public-count collector does not require an API key.

## Local preview

The dashboard is a static page. From the repository root, run:

```bash
python -m http.server 8080
```

Then open http://localhost:8080.

The collector uses only the Python standard library:

```bash
python collector.py
```

Optional environment variables:

- `AZURACAST_BASE_URL`: station service base URL. Defaults to `https://radio.913aycltfm.com`.

## Data retention

The collector retains up to 30 days of timestamped samples in `data/metrics.json`. Older or malformed timestamp entries are skipped during retention cleanup. Each successful collection commits updated metrics to `main`, then the workflow publishes the dashboard.

## Repository structure

```text
.
├── .github/workflows/
│   ├── collect.yml
│   └── import-history.yml
├── data/
│   ├── historical_reports.json
│   └── metrics.json
├── index.html
├── collector.py
├── import_historical.py
├── requirements.txt
└── README.md
```
