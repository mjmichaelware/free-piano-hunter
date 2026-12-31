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

`.github/workflows/scan.yml` runs on a schedule and can also be started manually (`workflow_dispatch`). GitHub Actions is the always-on host if the phone is not a reliable cron machine. Alerts go straight from the scanner to your ntfy topic.

GitHub cron is UTC. The committed schedule is written for Mountain Standard Time (UTC-7):

| Cron (UTC) | Mountain Standard Time |
| --- | --- |
| `*/15 14-23 * * *` | every 15 minutes, 07:00-16:45 |
| `*/15 0-4 * * *` | every 15 minutes, 17:00-21:45 |
| `0 6,7,10 * * *` | 23:00, 00:00, 03:00 |

During daylight saving time (MDT, UTC-6) each run lands one hour later locally. GitHub may delay scheduled runs.

The workflow scans Craigslist, OfferUp, Trash Nothing, and Nextdoor. KSL and Facebook stay off because they block plain HTTP or need a login.

`FPH_SEED_FIRST_RUN=1` makes the first run, or any run whose saved history is empty, record existing listings without sending alerts. Later runs alert only on new listings.

To send one test push without scanning, run the workflow manually with **test_notification** checked.

Do not put a real ZIP, coordinates, or ntfy topic in the workflow file. Store them as repository secrets. The scan step sets `FPH_PUBLIC_LOG=1`, so public Actions logs omit your ZIP, coordinates, and ntfy topic.

Seen listings are encrypted with `FPH_STATE_KEY` and saved as `data/hunter.db.enc` in the Actions cache. The cache key is `fph-hunter-db-<run id>` and does not include location. Do not publish `data/` as an artifact.

### Enable from the GitHub website on a phone

You can do this in the phone browser. If **Settings** is missing, switch the browser to desktop mode.

1. Open `https://github.com/mjmichaelware/free-piano-hunter` and sign in. Use your fork if you cloned the project.
2. Open **Settings → Secrets and variables → Actions → New repository secret**.
3. Add each secret below. Type the value in the form; do not paste secrets into the workflow file or a public issue.
   - `FPH_ZIP` — your postal code
   - `FPH_LAT` and `FPH_LON` — optional coordinates; use `0.0` if the scanner should look up the ZIP
   - `FPH_RADIUS_MILES` — for example `5`
   - `FPH_TIMEZONE` — for example `America/Denver`
   - `FPH_NTFY_TOPIC` — your private ntfy topic
   - `FPH_STATE_KEY` — a long random passphrase used only to encrypt listing history
4. Open **Actions**. If GitHub asks to enable workflows, enable them.
5. Open **Scan classifieds → Run workflow** once to confirm a manual run succeeds.
6. The timer is already on in `scan.yml`. To change it, edit the `schedule:` block (cron times are UTC).

GitHub may delay scheduled runs on a public repository. If the schedule stops after a long quiet period, run the workflow manually once from the Actions tab.

Optional computer commands for the same secrets:

```sh
gh auth login
gh secret set FPH_ZIP
gh secret set FPH_LAT
gh secret set FPH_LON
gh secret set FPH_RADIUS_MILES
gh secret set FPH_TIMEZONE
gh secret set FPH_NTFY_TOPIC
gh secret set FPH_STATE_KEY
gh secret set FPH_OFFERUP_CITY
gh secret set FPH_TRASHNOTHING_GROUP
gh secret set FPH_NEXTDOOR_CITY
```

## Google Cloud

Cloud Run Jobs plus Cloud Scheduler, with Cloud Storage or Firestore for state. Exact `gcloud` commands are in [INTEGRATIONS.md](INTEGRATIONS.md#google-cloud-run-jobs--cloud-scheduler). Nothing in this repository deploys itself.
