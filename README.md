# Free Piano Hunter

![Banner for Free Piano Hunter: a digital piano at dusk with a location pin and alert bell, captioned open-source and community-driven](docs/assets/banner.jpg)

[![CI](https://github.com/mjmichaelware/free-piano-hunter/actions/workflows/ci.yml/badge.svg)](https://github.com/mjmichaelware/free-piano-hunter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/MCP-stdio-6f42c1.svg)](docs/MCP.md)

Watch local classifieds for **free electric, digital, or electronic 88-key pianos** with weighted keys, hammer action, graded hammer, GHA, or progressive hammer action — and get an alert when one appears.

Free Piano Hunter is a read-only monitor. It searches public listings, scores them with a built-in classifier and a small model lookup table, stores results in SQLite, and notifies you through optional channels. Location, search terms, and schedule live in a gitignored local config so a public clone does not publish your ZIP code.

## Features

- Craigslist search through the public JSON endpoint, with rate limiting and local distance filtering
- Optional KSL Classifieds and Facebook Marketplace probes that report when those sites block plain HTTP or require login
- Ingest from a user-provided JSON file or forwarded saved-search alert emails
- Unattended scoring that keeps 88-key weighted/hammer digital pianos and drops acoustics, short keyboards, unweighted boards, and accessories
- Lookup table of common Yamaha, Casio, Roland, Kawai, Korg, Alesis, and Donner models
- Optional LLM classifier (OpenAI-compatible, Gemini, xAI, or local Ollama), off by default
- Alerts: ntfy.sh, Pushover, Telegram, Discord, Slack, generic webhook, SMTP email, Termux
- SQLite history, optional Google Sheets or Drive export, optional GitHub issue on a match
- Scheduling with cron, systemd, Docker, a built-in loop, GitHub Actions (disabled by default), and Google Cloud Run Jobs
- MCP server with `scan`, `list_candidates`, `mark_listing`, and `show_status`

## Quick start

### Linux

```sh
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
./install.sh
nano config.toml   # set location.zip, and lat/lon if you know them
.venv/bin/free-piano-hunter scan --craigslist-only
```

If `nano` is not installed: `sudo apt-get install -y nano` (Debian/Ubuntu) or use another editor.

### macOS

```sh
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
./install.sh
open -e config.toml   # set location.zip
.venv/bin/free-piano-hunter scan --craigslist-only
```

### Termux on Android

Termux does not ship Python or nano. Install those first. `install.sh` uses `python3` when it exists and falls back to `python`.

```sh
pkg update && pkg install -y python git nano
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
./install.sh
nano config.toml
.venv/bin/free-piano-hunter scan --craigslist-only
```

The package depends on `tzdata` so IANA zones such as `America/Denver` work on Termux with Python 3.13. Enable Termux notifications in `config.toml` (`[alerts.termux] enabled = true`) after installing the Termux:API app and `pkg install termux-api`. For repeating scans on the phone, see the Termux section in [docs/SCHEDULING.md](docs/SCHEDULING.md): start `crond` and keep Termux awake with `termux-wake-lock`. If the phone should not stay awake, use GitHub Actions as the always-on host and enable the schedule from the GitHub website as described in that same document. The schedule stays off until you uncomment it.

### Remote Linux server over SSH

```sh
ssh user@your-server
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
./install.sh
nano config.toml
.venv/bin/free-piano-hunter scan --craigslist-only
```

If the server has no `nano`, install it or edit `config.toml` with `vi`.

`install.sh` creates `.venv`, installs the package, copies `config.example.toml` to `config.toml` if needed, and creates `data/`.

Other commands:

```sh
.venv/bin/free-piano-hunter --help
.venv/bin/free-piano-hunter classify "Yamaha P-125 digital piano" --description "88 keys, weighted GHS, free"
.venv/bin/free-piano-hunter list --status match
.venv/bin/free-piano-hunter mark craigslist:123 --status rejected --reason "Acoustic upright"
.venv/bin/free-piano-hunter status
.venv/bin/free-piano-hunter mcp
```

## Configuration

Copy the example and edit it. The committed example uses placeholders only:

```toml
[location]
zip = "YOUR_ZIP"
lat = 0.0
lon = 0.0
radius_miles = 5.0
timezone = "UTC"
```

Environment variables override the file, which is the right approach on a server or in CI:

| Variable | Purpose |
| --- | --- |
| `FPH_CONFIG` | Path to `config.toml` |
| `FPH_ZIP`, `FPH_LAT`, `FPH_LON`, `FPH_RADIUS_MILES` | Search center and radius |
| `FPH_TIMEZONE` | IANA timezone for timestamps and the scheduler |
| `FPH_DATA_DIR` | SQLite, photos, and JSON output |
| `NTFY_TOPIC` / `FPH_NTFY_TOPIC` | Enable ntfy alerts |
| `OPENAI_API_KEY`, `GEMINI_API_KEY`, `XAI_API_KEY` | Optional LLM classifier |

`config.toml`, `.env`, `data/`, and credential files are gitignored. Full details: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Example alert

A match on ntfy.sh looks like this:

```text
Title:    Free piano match: Yamaha P-125
Priority: high
Photo:    listing image
Click:    https://www.craigslist.org/view/d/example-listing/abc123

Yamaha P-125 digital piano
Status: match (score 105)
Model: Yamaha P-125
Keys: 88
Action: GHS graded hammer
Distance: 2.1 miles
88 keys, weighted GHS, free curb alert
```

Tapping the notification opens the listing. Other channels receive the same title, body, photo URL, and link.

## Architecture

```mermaid
flowchart LR
  subgraph sources [Sources]
    CL[Craigslist JSON]
    JSON[JSON file]
    EML[Alert emails]
    KSL[KSL optional]
    FB[Facebook optional]
  end
  subgraph core [Hunter]
    CFG[config.toml / env]
    SCAN[scan]
    SCORE[classifier + model table]
    LLM[optional LLM]
    DB[(SQLite)]
  end
  subgraph out [Outputs]
    NTFY[ntfy / Pushover / Telegram]
    HOOK[Discord / Slack / webhook]
    MAIL[SMTP / Termux]
    SHEET[Sheets / Drive / GitHub]
    MCP[MCP tools]
  end
  CFG --> SCAN
  CL --> SCAN
  JSON --> SCAN
  EML --> SCAN
  KSL --> SCAN
  FB --> SCAN
  SCAN --> SCORE --> LLM --> DB
  DB --> NTFY
  DB --> HOOK
  DB --> MAIL
  DB --> SHEET
  DB --> MCP
```

Default cadence is every 30 minutes from 08:00 to 21:00 local time, plus scans at 00:00, 03:00, and 06:00. See [docs/SCHEDULING.md](docs/SCHEDULING.md).

## Sources and privacy

Craigslist is the unattended source. The scanner waits about 1.15 seconds between requests, stops a source after HTTP 429 or repeated 403, and filters by your coordinates.

KSL and Facebook Marketplace often return 403 or a login page. Free Piano Hunter does **not** bypass captchas, evade bot protection, or scrape credentials. Enable those sources only if you want a status report, or feed listings in through JSON or saved-search emails. Details: [docs/SOURCES.md](docs/SOURCES.md).

This repository is public. Keep your ZIP, coordinates, API keys, and webhook URLs in `config.toml`, environment variables, or GitHub secrets.

## Documentation

- [Configuration](docs/CONFIGURATION.md)
- [Integrations and exact setup commands](docs/INTEGRATIONS.md)
- [Classification](docs/CLASSIFICATION.md)
- [Sources](docs/SOURCES.md)
- [Scheduling, Docker, GitHub Actions, Google Cloud](docs/SCHEDULING.md)
- [MCP server](docs/MCP.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)

## Development

```sh
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

On Termux, use `python -m venv .venv` if `python3` is not on `PATH`.

Tests use fixtures and never hit the network.

## License

MIT © 2026 Michael Ware. See [LICENSE](LICENSE).
