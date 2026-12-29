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

Use the timezone of the machine, or set `TZ=` in the crontab to match `location.timezone`. Create `data/` first (`mkdir -p data`) so the log redirect succeeds. `$HOME` in a crontab is expanded by cron on most systems; if it is not, replace it with the absolute project path.

## Termux on Android

Termux does not start cron for you, and Android will freeze Termux when the screen turns off unless a wake lock is held.

```sh
pkg update && pkg install -y cronie termux-api
termux-wake-lock
crond
export EDITOR=nano
crontab -e
```

Use absolute paths. `$HOME` on Termux is `/data/data/com.termux/files/home`:

```cron
# Daytime: every 30 minutes, 08:00-21:30
*/30 8-21 * * * /data/data/com.termux/files/home/free-piano-hunter/.venv/bin/free-piano-hunter --config /data/data/com.termux/files/home/free-piano-hunter/config.toml scan --craigslist-only >> /data/data/com.termux/files/home/free-piano-hunter/data/scan.log 2>&1
# Night: 00:00, 03:00, 06:00
0 0,3,6 * * * /data/data/com.termux/files/home/free-piano-hunter/.venv/bin/free-piano-hunter --config /data/data/com.termux/files/home/free-piano-hunter/config.toml scan --craigslist-only >> /data/data/com.termux/files/home/free-piano-hunter/data/scan.log 2>&1
```

Keep the Termux notification / wake lock enabled, and disable battery optimization for Termux in Android settings. If you close Termux, Android may kill `crond`. After a reboot, open Termux and run `termux-wake-lock` and `crond` again. Optional: install Termux:Boot and put those two commands in `~/.termux/boot/start-fph.sh`.

`crond` must be running (`ps aux | grep crond`) or crontab entries never fire. Release the wake lock later with `termux-wake-unlock` if you stop scanning.

The built-in loop also works in a Termux session that stays open:

```sh
termux-wake-lock
.venv/bin/free-piano-hunter schedule
```

## systemd timer

```sh
sudo cp deploy/systemd/free-piano-hunter.service /etc/systemd/system/
sudo cp deploy/systemd/free-piano-hunter.timer /etc/systemd/system/
sudo cp deploy/systemd/free-piano-hunter-night.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now free-piano-hunter.timer free-piano-hunter-night.timer
```

Edit `User=` and paths in the unit files first. The committed service uses `User=piano` and `/opt/free-piano-hunter`. User-level units can live in `~/.config/systemd/user/`.

## Docker

Create a local config before the first container run:

```sh
cp config.example.toml config.toml
# edit config.toml and replace YOUR_ZIP
mkdir -p data
docker compose build
docker compose run --rm hunter scan --craigslist-only
```

`docker-compose.yml` mounts `config.toml` and `data/`. For a long-running scheduler:

```sh
docker compose --profile schedule up -d
```

The image installs the `gcp` extra so Cloud Storage state works if you later point the same image at Cloud Run.

## GitHub Actions

`.github/workflows/scan.yml` is **disabled by default**. It only runs when started manually (`workflow_dispatch`). To enable a schedule, uncomment the `schedule:` block and add repository secrets:

```sh
gh auth login
gh secret set FPH_ZIP
gh secret set FPH_LAT
gh secret set FPH_LON
gh secret set FPH_RADIUS_MILES
gh secret set FPH_TIMEZONE
gh secret set FPH_NTFY_TOPIC
```

- `FPH_ZIP`, `FPH_LAT`, `FPH_LON`, `FPH_RADIUS_MILES`, `FPH_TIMEZONE`
- Optional alert secrets such as `FPH_NTFY_TOPIC`

Do not put a real ZIP in the workflow file.

The workflow restores `data/hunter.db` from the GitHub Actions cache before the scan and saves it afterward. That keeps seen listings across ephemeral runners so the same ad is not re-alerted. The cache key does not contain location. Do not publish `data/` as an artifact.

## Google Cloud

Cloud Run Jobs plus Cloud Scheduler, with Cloud Storage or Firestore for state. Exact `gcloud` commands are in [INTEGRATIONS.md](INTEGRATIONS.md#google-cloud-run-jobs--cloud-scheduler). Nothing in this repository deploys itself.
