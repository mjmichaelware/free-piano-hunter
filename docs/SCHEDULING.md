# Scheduling

Default cadence: every 30 minutes from 08:00 through 21:00 in `location.timezone`, plus 00:00, 03:00, and 06:00.

```toml
[schedule]
day_start_hour = 8
day_end_hour = 21
day_interval_minutes = 30
night_hours = [0, 3, 6]
```

The built-in loop:

```sh
.venv/bin/free-piano-hunter schedule
```

## cron

```sh
crontab -e
```

```cron
# Daytime: every 30 minutes, 08:00-21:30
*/30 8-21 * * * cd "$HOME/free-piano-hunter" && .venv/bin/free-piano-hunter scan --craigslist-only >> data/scan.log 2>&1
# Night: 00:00, 03:00, 06:00
0 0,3,6 * * * cd "$HOME/free-piano-hunter" && .venv/bin/free-piano-hunter scan --craigslist-only >> data/scan.log 2>&1
```

Use the timezone of the machine, or set `TZ=` in the crontab to match `location.timezone`.

## systemd timer

```sh
sudo cp deploy/systemd/free-piano-hunter.service /etc/systemd/system/
sudo cp deploy/systemd/free-piano-hunter.timer /etc/systemd/system/
sudo cp deploy/systemd/free-piano-hunter-night.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now free-piano-hunter.timer free-piano-hunter-night.timer
```

Edit `User=` and paths in the unit files first. User-level units can live in `~/.config/systemd/user/`.

## Docker

```sh
docker compose build
docker compose run --rm hunter scan --craigslist-only
```

`docker-compose.yml` mounts `config.toml` and `data/`. For a long-running scheduler:

```sh
docker compose --profile schedule up -d
```

## GitHub Actions

`.github/workflows/scan.yml` is **disabled by default**. It only runs when started manually (`workflow_dispatch`). To enable a schedule, uncomment the `schedule:` block and add repository secrets:

- `FPH_ZIP`, `FPH_LAT`, `FPH_LON`, `FPH_RADIUS_MILES`, `FPH_TIMEZONE`
- Optional alert secrets such as `FPH_NTFY_TOPIC`

Do not put a real ZIP in the workflow file.

## Google Cloud

Cloud Run Jobs plus Cloud Scheduler, with Cloud Storage or Firestore for state. Exact `gcloud` commands are in [INTEGRATIONS.md](INTEGRATIONS.md#google-cloud-run-jobs--cloud-scheduler). Nothing in this repository deploys itself.
