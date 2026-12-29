"""Optional Google Sheets, Drive, Cloud Storage, and Firestore helpers.

These imports stay optional so the core install does not need Google libraries.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import HunterError


def _credentials(cfg: AppConfig):
    google = cfg.section("google")
    path = google.get("credentials_file") or ""
    if not path:
        raise HunterError("Set google.credentials_file or GOOGLE_APPLICATION_CREDENTIALS")
    try:
        from google.oauth2 import service_account
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[google]'") from exc
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive.file",
    ]
    return service_account.Credentials.from_service_account_file(path, scopes=scopes)


def append_sheet(cfg: AppConfig, items: list[dict[str, Any]]) -> str:
    google = cfg.section("google")
    if not google.get("sheets_enabled"):
        return "skipped"
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[google]'") from exc
    creds = _credentials(cfg)
    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    values = []
    for item in items:
        values.append(
            [
                item.get("key"),
                item.get("status"),
                item.get("score"),
                item.get("title"),
                item.get("url"),
                item.get("distance_miles"),
                item.get("matched_model"),
            ]
        )
    if not values:
        return "empty"
    service.spreadsheets().values().append(
        spreadsheetId=google["sheets_id"],
        range="A1",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": values},
    ).execute()
    return f"appended {len(values)}"


def upload_drive(cfg: AppConfig, path: Path) -> str:
    google = cfg.section("google")
    if not google.get("drive_enabled"):
        return "skipped"
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[google]'") from exc
    creds = _credentials(cfg)
    service = build("drive", "v3", credentials=creds, cache_discovery=False)
    metadata: dict[str, Any] = {"name": path.name}
    folder = google.get("drive_folder_id")
    if folder:
        metadata["parents"] = [folder]
    media = MediaFileUpload(str(path), resumable=False)
    created = service.files().create(body=metadata, media_body=media, fields="id").execute()
    return created.get("id") or "uploaded"


def gcs_download_state(cfg: AppConfig, dest: Path) -> str:
    google = cfg.section("google")
    if not google.get("gcs_enabled"):
        return "skipped"
    try:
        from google.cloud import storage
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[gcp]'") from exc
    client = storage.Client()
    bucket = client.bucket(google["gcs_bucket"])
    blob = bucket.blob(google.get("gcs_object") or "free-piano-hunter/hunter.db")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if blob.exists():
        blob.download_to_filename(str(dest))
        return "downloaded"
    return "missing"


def gcs_upload_state(cfg: AppConfig, src: Path) -> str:
    google = cfg.section("google")
    if not google.get("gcs_enabled"):
        return "skipped"
    try:
        from google.cloud import storage
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[gcp]'") from exc
    client = storage.Client()
    bucket = client.bucket(google["gcs_bucket"])
    blob = bucket.blob(google.get("gcs_object") or "free-piano-hunter/hunter.db")
    blob.upload_from_filename(str(src))
    return "uploaded"


def firestore_write_run(cfg: AppConfig, summary: dict[str, Any]) -> str:
    google = cfg.section("google")
    if not google.get("firestore_enabled"):
        return "skipped"
    try:
        from google.cloud import firestore
    except ImportError as exc:
        raise HunterError("Install optional extras: pip install 'free-piano-hunter[gcp]'") from exc
    client = firestore.Client()
    collection = google.get("firestore_collection") or "free_piano_hunter"
    client.collection(collection).document("last_run").set(json.loads(json.dumps(summary, default=str)))
    return "written"
