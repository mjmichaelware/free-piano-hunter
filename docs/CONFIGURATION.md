# Configuration

Free Piano Hunter reads settings from the first file that exists:

1. `FPH_CONFIG` if set
2. `./config.toml`
3. `$XDG_CONFIG_HOME/free-piano-hunter/config.toml` or `~/.config/free-piano-hunter/config.toml`
4. `/etc/free-piano-hunter/config.toml`

Environment variables override file values. Secrets belong in the environment or a secret manager, not in git.

## Create a local file

```sh
./install.sh
# or, after install:
.venv/bin/free-piano-hunter init
```

Then edit `config.toml`. The committed `config.example.toml` uses `YOUR_ZIP` and `0.0` coordinates.

## Location

| Key | Meaning |
| --- | --- |
| `location.zip` | Postal code sent to Craigslist as `postal=` |
| `location.lat` / `location.lon` | Center for haversine distance filtering |
| `location.radius_miles` | Keep listings at or inside this distance |
| `location.timezone` | IANA name such as `America/Chicago` |
| `location.craigslist_site` | Optional site slug (`chicago`, `sfbay`, …) |
| `location.city_slug` | Default city slug for optional OfferUp, Trash Nothing, and Nextdoor sources |
| `location.offerup_city` | OfferUp city slug, for example `your-city-st` |
| `location.trashnothing_group` | Trash Nothing group slug, for example `your-city-freecycle` |
| `location.nextdoor_city` | Nextdoor Marketplace city slug, for example `your-city--st` |
| `location.geocode_zip` | If coordinates are `0.0`, look up a ZIP centroid at scan time |

If a listing has no coordinates, it is kept with a location warning so you can still review it.

Equivalent environment variables: `FPH_ZIP`, `FPH_LAT`, `FPH_LON`, `FPH_RADIUS_MILES`, `FPH_TIMEZONE`, `FPH_CRAIGSLIST_SITE`, `FPH_CITY_SLUG`, `FPH_OFFERUP_CITY`, `FPH_TRASHNOTHING_GROUP`, `FPH_NEXTDOOR_CITY`.

## Search

`search.terms` is the Craigslist query list. The scanner joins terms with `|`. `search.wider_radius_miles` is used by `--include-wider` and `--near-misses`.

## Sources

```toml
[sources]
craigslist = true
ksl = false
facebook = false
offerup = false
trashnothing = false
nextdoor = false
json_file = ""
email_dir = ""
rate_limit_seconds = 1.15
```

Point `json_file` at a file shaped like `examples/listings.json`. Point `email_dir` at a folder of `.eml` or `.txt` saved-search alerts.

## Classification

Built-in scoring always runs. To enable an LLM second opinion:

```toml
[classify]
llm_enabled = true
llm_provider = "openai"   # openai, openai-compatible, gemini, xai, ollama
llm_model = "gpt-6-luna"
llm_base_url = ""         # required for a custom OpenAI-compatible server
alert_on = ["match"]
```

Set the matching API key in the environment. Ollama needs no key.

## Storage

SQLite defaults to `data/hunter.db` beside `config.toml`. Override with `storage.data_dir`, `storage.sqlite_path`, `FPH_DATA_DIR`, or `FPH_SQLITE_PATH`.

## Alerts and exports

Every integration is off until `enabled = true` **and** the required token, URL, or topic is present. See [INTEGRATIONS.md](INTEGRATIONS.md).
