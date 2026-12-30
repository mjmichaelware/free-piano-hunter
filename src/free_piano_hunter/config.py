"""Load location, search, and integration settings from a local file and the environment."""

from __future__ import annotations

import os
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from free_piano_hunter.errors import ConfigError

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib  # type: ignore


DEFAULT_TERMS = [
    "piano",
    "keyboard",
    "digital piano",
    "electric piano",
    "electronic piano",
    "electronic keyboard",
    "digital keyboard",
    "electric keyboard",
    "yamaha",
    "casio",
    "roland",
    "korg",
    "kawai",
    "clavinova",
    "privia",
    "alesis",
    "donner",
    "88 key",
    "88-key",
    "full size keys",
    "weighted",
    "hammer action",
    "graded hammer",
    "GHA",
    "progressive hammer",
    "synth",
    "synthesizer",
    "midi",
]

PLACEHOLDER_ZIPS = {"", "YOUR_ZIP", "00000", "XXXXX"}


def _xdg_config() -> Path:
    root = os.environ.get("XDG_CONFIG_HOME")
    if root:
        return Path(root) / "free-piano-hunter" / "config.toml"
    return Path.home() / ".config" / "free-piano-hunter" / "config.toml"


def default_config_paths() -> list[Path]:
    paths: list[Path] = []
    env_path = os.environ.get("FPH_CONFIG")
    if env_path:
        paths.append(Path(env_path).expanduser())
    paths.extend(
        [
            Path.cwd() / "config.toml",
            _xdg_config(),
            Path("/etc/free-piano-hunter/config.toml"),
        ]
    )
    return paths


def example_config_text() -> str:
    packaged = Path(__file__).resolve().parent / "data" / "config.example.toml"
    if packaged.exists():
        return packaged.read_text(encoding="utf-8")
    repo = Path(__file__).resolve().parents[2] / "config.example.toml"
    if repo.exists():
        return repo.read_text(encoding="utf-8")
    raise ConfigError("Could not find config.example.toml")


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _env_bool(name: str) -> bool | None:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return None
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str) -> float | None:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc


def _apply_env(data: dict[str, Any]) -> dict[str, Any]:
    loc = data.setdefault("location", {})
    if os.environ.get("FPH_ZIP"):
        loc["zip"] = os.environ["FPH_ZIP"].strip()
    lat = _env_float("FPH_LAT")
    lon = _env_float("FPH_LON")
    radius = _env_float("FPH_RADIUS_MILES")
    if lat is not None:
        loc["lat"] = lat
    if lon is not None:
        loc["lon"] = lon
    if radius is not None:
        loc["radius_miles"] = radius
    if os.environ.get("FPH_TIMEZONE"):
        loc["timezone"] = os.environ["FPH_TIMEZONE"].strip()
    if os.environ.get("FPH_CRAIGSLIST_SITE"):
        loc["craigslist_site"] = os.environ["FPH_CRAIGSLIST_SITE"].strip()
    if os.environ.get("FPH_CITY_SLUG"):
        loc["city_slug"] = os.environ["FPH_CITY_SLUG"].strip()
    if os.environ.get("FPH_OFFERUP_CITY"):
        loc["offerup_city"] = os.environ["FPH_OFFERUP_CITY"].strip()
    if os.environ.get("FPH_TRASHNOTHING_GROUP"):
        loc["trashnothing_group"] = os.environ["FPH_TRASHNOTHING_GROUP"].strip()
    if os.environ.get("FPH_NEXTDOOR_CITY"):
        loc["nextdoor_city"] = os.environ["FPH_NEXTDOOR_CITY"].strip()
    if os.environ.get("FPH_FACEBOOK_CITY"):
        loc["facebook_marketplace_city"] = os.environ["FPH_FACEBOOK_CITY"].strip()

    sources = data.setdefault("sources", {})
    for key, env_name in [
        ("craigslist", "FPH_SOURCE_CRAIGSLIST"),
        ("ksl", "FPH_SOURCE_KSL"),
        ("facebook", "FPH_SOURCE_FACEBOOK"),
        ("offerup", "FPH_SOURCE_OFFERUP"),
        ("trashnothing", "FPH_SOURCE_TRASHNOTHING"),
        ("nextdoor", "FPH_SOURCE_NEXTDOOR"),
    ]:
        flag = _env_bool(env_name)
        if flag is not None:
            sources[key] = flag
    if os.environ.get("FPH_JSON_FILE"):
        sources["json_file"] = os.environ["FPH_JSON_FILE"]
    if os.environ.get("FPH_EMAIL_DIR"):
        sources["email_dir"] = os.environ["FPH_EMAIL_DIR"]

    classify = data.setdefault("classify", {})
    llm_flag = _env_bool("FPH_LLM_ENABLED")
    if llm_flag is not None:
        classify["llm_enabled"] = llm_flag
    if os.environ.get("FPH_LLM_PROVIDER"):
        classify["llm_provider"] = os.environ["FPH_LLM_PROVIDER"]
    if os.environ.get("FPH_LLM_MODEL"):
        classify["llm_model"] = os.environ["FPH_LLM_MODEL"]
    if os.environ.get("FPH_LLM_BASE_URL"):
        classify["llm_base_url"] = os.environ["FPH_LLM_BASE_URL"]

    alerts = data.setdefault("alerts", {})
    ntfy = alerts.setdefault("ntfy", {})
    if os.environ.get("NTFY_TOPIC") or os.environ.get("FPH_NTFY_TOPIC"):
        ntfy["enabled"] = True
        ntfy["topic"] = os.environ.get("FPH_NTFY_TOPIC") or os.environ.get("NTFY_TOPIC")
    if os.environ.get("FPH_NTFY_SERVER"):
        ntfy["server"] = os.environ["FPH_NTFY_SERVER"]
    if os.environ.get("FPH_NTFY_TOKEN"):
        ntfy["token"] = os.environ["FPH_NTFY_TOKEN"]

    pushover = alerts.setdefault("pushover", {})
    if os.environ.get("PUSHOVER_TOKEN"):
        pushover["token"] = os.environ["PUSHOVER_TOKEN"]
        pushover["enabled"] = True
    if os.environ.get("PUSHOVER_USER"):
        pushover["user"] = os.environ["PUSHOVER_USER"]

    telegram = alerts.setdefault("telegram", {})
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        telegram["bot_token"] = os.environ["TELEGRAM_BOT_TOKEN"]
        telegram["enabled"] = True
    if os.environ.get("TELEGRAM_CHAT_ID"):
        telegram["chat_id"] = os.environ["TELEGRAM_CHAT_ID"]

    discord = alerts.setdefault("discord", {})
    if os.environ.get("DISCORD_WEBHOOK_URL"):
        discord["webhook_url"] = os.environ["DISCORD_WEBHOOK_URL"]
        discord["enabled"] = True

    slack = alerts.setdefault("slack", {})
    if os.environ.get("SLACK_WEBHOOK_URL"):
        slack["webhook_url"] = os.environ["SLACK_WEBHOOK_URL"]
        slack["enabled"] = True

    webhook = alerts.setdefault("webhook", {})
    if os.environ.get("FPH_WEBHOOK_URL"):
        webhook["url"] = os.environ["FPH_WEBHOOK_URL"]
        webhook["enabled"] = True

    smtp = alerts.setdefault("smtp", {})
    if os.environ.get("SMTP_HOST"):
        smtp["host"] = os.environ["SMTP_HOST"]
        smtp["enabled"] = True
    if os.environ.get("SMTP_PORT"):
        smtp["port"] = int(os.environ["SMTP_PORT"])
    if os.environ.get("SMTP_USER"):
        smtp["user"] = os.environ["SMTP_USER"]
    if os.environ.get("SMTP_PASSWORD"):
        smtp["password"] = os.environ["SMTP_PASSWORD"]
    if os.environ.get("SMTP_FROM"):
        smtp["from_addr"] = os.environ["SMTP_FROM"]
    if os.environ.get("SMTP_TO"):
        smtp["to_addr"] = os.environ["SMTP_TO"]

    storage = data.setdefault("storage", {})
    if os.environ.get("FPH_DATA_DIR"):
        storage["data_dir"] = os.environ["FPH_DATA_DIR"]
    if os.environ.get("FPH_SQLITE_PATH"):
        storage["sqlite_path"] = os.environ["FPH_SQLITE_PATH"]

    github = data.setdefault("github", {})
    if os.environ.get("GITHUB_TOKEN") or os.environ.get("FPH_GITHUB_TOKEN"):
        github["token"] = os.environ.get("FPH_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if os.environ.get("FPH_GITHUB_REPO"):
        github["repo"] = os.environ["FPH_GITHUB_REPO"]
        github["issues_enabled"] = True

    google = data.setdefault("google", {})
    if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        google["credentials_file"] = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
    if os.environ.get("FPH_SHEETS_ID"):
        google["sheets_id"] = os.environ["FPH_SHEETS_ID"]
        google["sheets_enabled"] = True
    if os.environ.get("FPH_DRIVE_FOLDER_ID"):
        google["drive_folder_id"] = os.environ["FPH_DRIVE_FOLDER_ID"]
        google["drive_enabled"] = True
    if os.environ.get("FPH_GCS_BUCKET"):
        google["gcs_bucket"] = os.environ["FPH_GCS_BUCKET"]
        google["gcs_enabled"] = True
    if os.environ.get("FPH_FIRESTORE_COLLECTION"):
        google["firestore_collection"] = os.environ["FPH_FIRESTORE_COLLECTION"]
        google["firestore_enabled"] = True

    return data


DEFAULTS: dict[str, Any] = {
    "location": {
        "zip": "YOUR_ZIP",
        "lat": 0.0,
        "lon": 0.0,
        "radius_miles": 5.0,
        "timezone": "UTC",
        "craigslist_site": "",
        "facebook_marketplace_city": "",
        "city_slug": "",
        "offerup_city": "",
        "trashnothing_group": "",
        "nextdoor_city": "",
        "geocode_zip": True,
    },
    "search": {
        "terms": DEFAULT_TERMS,
        "free_only": True,
        "include_possible": True,
        "wider_radius_miles": 50.0,
    },
    "sources": {
        "craigslist": True,
        "ksl": False,
        "facebook": False,
        "offerup": False,
        "trashnothing": False,
        "nextdoor": False,
        "json_file": "",
        "email_dir": "",
        "craigslist_fetch_details": True,
        "rate_limit_seconds": 1.15,
    },
    "classify": {
        "llm_enabled": False,
        "llm_provider": "openai",
        "llm_model": "",
        "llm_base_url": "",
        "alert_on": ["match"],
    },
    "schedule": {
        "day_start_hour": 8,
        "day_end_hour": 21,
        "day_interval_minutes": 30,
        "night_hours": [0, 3, 6],
    },
    "storage": {
        "data_dir": "",
        "sqlite_path": "",
    },
    "alerts": {
        "ntfy": {"enabled": False, "server": "https://ntfy.sh", "topic": "", "token": "", "priority": "high"},
        "pushover": {"enabled": False, "token": "", "user": ""},
        "telegram": {"enabled": False, "bot_token": "", "chat_id": ""},
        "discord": {"enabled": False, "webhook_url": ""},
        "slack": {"enabled": False, "webhook_url": ""},
        "webhook": {"enabled": False, "url": ""},
        "smtp": {
            "enabled": False,
            "host": "",
            "port": 587,
            "user": "",
            "password": "",
            "from_addr": "",
            "to_addr": "",
            "starttls": True,
        },
        "termux": {"enabled": False},
    },
    "github": {"issues_enabled": False, "repo": "", "token": ""},
    "google": {
        "credentials_file": "",
        "sheets_enabled": False,
        "sheets_id": "",
        "drive_enabled": False,
        "drive_folder_id": "",
        "gcs_enabled": False,
        "gcs_bucket": "",
        "gcs_object": "free-piano-hunter/hunter.db",
        "firestore_enabled": False,
        "firestore_collection": "free_piano_hunter",
    },
}


@dataclass
class LocationConfig:
    zip: str
    lat: float
    lon: float
    radius_miles: float
    timezone: str
    craigslist_site: str
    facebook_marketplace_city: str
    city_slug: str
    offerup_city: str
    trashnothing_group: str
    nextdoor_city: str
    geocode_zip: bool

    @property
    def has_coordinates(self) -> bool:
        return not (self.lat == 0.0 and self.lon == 0.0)


@dataclass
class AppConfig:
    raw: dict[str, Any]
    path: Path | None
    location: LocationConfig
    data_dir: Path
    sqlite_path: Path
    terms: list[str] = field(default_factory=list)

    def section(self, name: str) -> dict[str, Any]:
        value = self.raw.get(name) or {}
        if not isinstance(value, dict):
            raise ConfigError(f"Config section [{name}] must be a table")
        return value


def find_config_file(explicit: str | Path | None = None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.exists():
            raise ConfigError(f"Config file not found: {path}")
        return path
    for path in default_config_paths():
        if path.exists():
            return path
    return None


def load_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except Exception as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a TOML table")
    return data


def resolve_data_dir(raw: dict[str, Any], config_path: Path | None) -> Path:
    storage = raw.get("storage") or {}
    configured = (storage.get("data_dir") or "").strip()
    if configured:
        return Path(configured).expanduser()
    env = os.environ.get("FPH_DATA_DIR")
    if env:
        return Path(env).expanduser()
    if config_path is not None:
        return config_path.parent / "data"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "free-piano-hunter"
    return Path.home() / ".local" / "share" / "free-piano-hunter"


def load_config(explicit: str | Path | None = None, *, require_location: bool = True) -> AppConfig:
    path = find_config_file(explicit)
    data = deepcopy(DEFAULTS)
    if path is not None:
        data = _deep_merge(data, load_toml(path))
    data = _apply_env(data)

    loc_raw = data.get("location") or {}
    zip_code = str(loc_raw.get("zip") or "").strip()
    try:
        lat = float(loc_raw.get("lat") or 0.0)
        lon = float(loc_raw.get("lon") or 0.0)
        radius = float(loc_raw.get("radius_miles") or 5.0)
    except (TypeError, ValueError) as exc:
        raise ConfigError("location.lat, location.lon, and location.radius_miles must be numbers") from exc

    location = LocationConfig(
        zip=zip_code,
        lat=lat,
        lon=lon,
        radius_miles=radius,
        timezone=str(loc_raw.get("timezone") or "UTC"),
        craigslist_site=str(loc_raw.get("craigslist_site") or "").strip(),
        facebook_marketplace_city=str(loc_raw.get("facebook_marketplace_city") or "").strip(),
        city_slug=str(loc_raw.get("city_slug") or "").strip(),
        offerup_city=str(loc_raw.get("offerup_city") or "").strip(),
        trashnothing_group=str(loc_raw.get("trashnothing_group") or "").strip(),
        nextdoor_city=str(loc_raw.get("nextdoor_city") or "").strip(),
        geocode_zip=bool(loc_raw.get("geocode_zip", True)),
    )
    if require_location:
        if location.zip in PLACEHOLDER_ZIPS:
            raise ConfigError(
                "Set location.zip in config.toml or FPH_ZIP. "
                "Copy config.example.toml to config.toml and replace YOUR_ZIP."
            )
        if radius <= 0:
            raise ConfigError("location.radius_miles must be greater than 0")

    data_dir = resolve_data_dir(data, path)
    sqlite_configured = str((data.get("storage") or {}).get("sqlite_path") or "").strip()
    sqlite_path = Path(sqlite_configured).expanduser() if sqlite_configured else data_dir / "hunter.db"
    terms = list((data.get("search") or {}).get("terms") or DEFAULT_TERMS)
    return AppConfig(
        raw=data,
        path=path,
        location=location,
        data_dir=data_dir,
        sqlite_path=sqlite_path,
        terms=terms,
    )


def llm_api_key(provider: str) -> str:
    provider = (provider or "").lower()
    mapping = {
        "openai": ["OPENAI_API_KEY", "FPH_LLM_API_KEY"],
        "openai-compatible": ["FPH_LLM_API_KEY", "OPENAI_API_KEY"],
        "xai": ["XAI_API_KEY", "FPH_LLM_API_KEY"],
        "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "FPH_LLM_API_KEY"],
        "ollama": ["FPH_LLM_API_KEY"],
    }
    for name in mapping.get(provider, ["FPH_LLM_API_KEY"]):
        value = os.environ.get(name)
        if value:
            return value
    return ""
