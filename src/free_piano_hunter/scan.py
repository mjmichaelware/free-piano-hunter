"""Run a scan across configured sources, classify, store, and alert."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from free_piano_hunter.classify import apply_classification, classify_listing
from free_piano_hunter.config import AppConfig
from free_piano_hunter.errors import Unavailable
from free_piano_hunter.export.github_issues import create_issue
from free_piano_hunter.export.google import append_sheet, firestore_write_run, gcs_download_state, gcs_upload_state, upload_drive
from free_piano_hunter.geocode import geocode_zip
from free_piano_hunter.http import HTTP
from free_piano_hunter.llm import classify_with_llm
from free_piano_hunter.notify import notify_matches
from free_piano_hunter.sources.craigslist import RELEVANT, collect_craigslist, fetch_detail
from free_piano_hunter.sources.email_ingest import load_email_dir
from free_piano_hunter.sources.facebook import check_facebook
from free_piano_hunter.sources.jsonfile import load_json_listings
from free_piano_hunter.sources.ksl import check_ksl
from free_piano_hunter.sources.nextdoor import collect_nextdoor
from free_piano_hunter.sources.offerup import collect_offerup
from free_piano_hunter.sources.trashnothing import collect_trashnothing
from free_piano_hunter.store import Store
from free_piano_hunter.timeutil import now_iso


def atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def ensure_coordinates(http: HTTP, cfg: AppConfig) -> None:
    if cfg.location.has_coordinates:
        return
    if not cfg.location.geocode_zip:
        return
    lat, lon, _place = geocode_zip(http, cfg.location.zip)
    cfg.location.lat = lat
    cfg.location.lon = lon


def _already_seen(store: Store, item: dict[str, Any], include_all: bool) -> bool:
    if include_all:
        return False
    prev = store.get(item["key"])
    if not prev:
        return False
    became_free = prev.get("price") not in (0, None) and item.get("free_confirmed")
    return not became_free


def run_scan(
    cfg: AppConfig,
    *,
    include_all: bool = False,
    photos: bool = False,
    include_wider: bool = False,
    near_misses: bool = False,
    craigslist_only: bool = False,
    strict: bool = False,
    dry_run: bool = False,
) -> tuple[dict[str, Any], int]:
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    google = cfg.section("google")
    if google.get("gcs_enabled") and not dry_run:
        try:
            gcs_download_state(cfg, cfg.sqlite_path)
        except Exception:
            pass

    store = Store(cfg.sqlite_path)
    started = now_iso(cfg.location.timezone)
    sources_cfg = cfg.section("sources")
    http = HTTP(rate_limit_seconds=float(sources_cfg.get("rate_limit_seconds") or 1.15))
    result: dict[str, Any] = {
        "checked_at": started,
        "timezone": cfg.location.timezone,
        "center": {
            "zip": cfg.location.zip,
            "lat": cfg.location.lat,
            "lon": cfg.location.lon,
        },
        "radius_miles": cfg.location.radius_miles,
        "sources": {},
        "candidates": [],
        "rejected": [],
        "outside_radius_candidates": [],
        "alerts": [],
    }

    try:
        ensure_coordinates(http, cfg)
        result["center"]["lat"] = cfg.location.lat
        result["center"]["lon"] = cfg.location.lon
    except Exception as exc:
        result["sources"]["geocode"] = {"status": "failed", "errors": [str(exc)]}

    collected: dict[str, dict[str, Any]] = {}
    if sources_cfg.get("craigslist", True):
        rows, status = collect_craigslist(http, cfg, near_misses=near_misses, include_wider=include_wider)
        collected.update(rows)
        result["sources"]["craigslist"] = status
    else:
        result["sources"]["craigslist"] = {"status": "not_checked", "errors": [], "message": "Disabled in config."}

    skipped = 0
    photos_dir = cfg.data_dir / "photos"
    radius = cfg.location.radius_miles
    wider = float((cfg.raw.get("search") or {}).get("wider_radius_miles") or 50)
    fetch_details = bool(sources_cfg.get("craigslist_fetch_details", True))
    craigslist_status = result["sources"].get("craigslist") or {}

    for item in sorted(collected.values(), key=lambda x: x["distance_miles"] if x.get("distance_miles") is not None else 9999):
        wide = item.pop("_wide", False)
        dist = item.get("distance_miles")
        if near_misses:
            if dist is not None and dist > wider:
                continue
            if not RELEVANT.search(item.get("title") or ""):
                continue
        else:
            if dist is not None and dist > radius:
                if include_wider and wide and dist <= wider:
                    pass
                else:
                    continue
            if item.get("category") != "zip" and item.get("price") not in (0, 1, None):
                continue
        if _already_seen(store, item, include_all):
            skipped += 1
            continue
        if fetch_details and item.get("source") == "craigslist":
            if "craigslist" in http.blocked:
                item["detail_status"] = "not fetched: Craigslist stopped"
            else:
                try:
                    fetch_detail(http, cfg, item, download_dir=photos_dir if photos else None)
                except Exception as exc:
                    item["detail_status"] = "error"
                    item["detail_error"] = str(exc)
                    craigslist_status.setdefault("errors", []).append(str(exc))
                    craigslist_status["status"] = "partial"
        if item.get("detail_status") == "unavailable" and not include_all:
            continue
        classification = classify_listing(item, near_misses=near_misses)
        classification = classify_with_llm(http, cfg, item, classification)
        apply_classification(item, classification)
        if classification.status == "rejected" and not include_all:
            result["rejected"].append(item)
            if not dry_run:
                store.upsert_listing(item, started)
            continue
        if not near_misses and not item.get("free_confirmed") and classification.status != "near_miss":
            if item.get("detail_status") == "ok":
                result["rejected"].append(item)
                if not dry_run:
                    store.upsert_listing(item, started)
                continue
        if dist is not None and dist > radius:
            if include_wider and dist <= wider:
                result["outside_radius_candidates"].append(item)
            elif near_misses:
                result["candidates"].append(item)
        else:
            if dist is None:
                item["location_warning"] = "Distance unknown; verify location."
            result["candidates"].append(item)
        if not dry_run:
            store.upsert_listing(item, started)

    result["skipped_seen"] = skipped

    extra_sources = []
    json_file = (sources_cfg.get("json_file") or "").strip()
    email_dir = (sources_cfg.get("email_dir") or "").strip()
    if json_file:
        extra_sources.append(("json", lambda: load_json_listings(json_file, cfg)))
    if email_dir:
        extra_sources.append(("email", lambda: load_email_dir(email_dir)))
    if not craigslist_only:
        if sources_cfg.get("ksl"):
            extra_sources.append(("ksl", lambda: check_ksl(http)))
        else:
            result["sources"]["ksl"] = {
                "status": "not_checked",
                "errors": [],
                "message": "KSL is optional and off by default. Enable sources.ksl to probe it.",
            }
        if sources_cfg.get("facebook"):
            extra_sources.append(("facebook", lambda: check_facebook(http, cfg)))
        else:
            result["sources"]["facebook"] = {
                "status": "not_checked",
                "errors": [],
                "message": "Facebook Marketplace is optional and off by default. It usually needs a signed-in browser.",
            }
    else:
        result["sources"]["ksl"] = {"status": "not_checked", "errors": [], "message": "Skipped by --craigslist-only."}
        result["sources"]["facebook"] = {"status": "not_checked", "errors": [], "message": "Skipped by --craigslist-only."}

    public_html_sources = [
        ("offerup", collect_offerup, "OfferUp is optional and off by default. Enable sources.offerup and set a city slug."),
        ("trashnothing", collect_trashnothing, "Trash Nothing is optional and off by default. Enable sources.trashnothing and set a group slug."),
        ("nextdoor", collect_nextdoor, "Nextdoor is optional and off by default. Enable sources.nextdoor and set a city slug."),
    ]
    html_collectors = []
    if not craigslist_only:
        for name, collector, disabled_message in public_html_sources:
            if sources_cfg.get(name):
                html_collectors.append((name, collector))
            else:
                result["sources"][name] = {
                    "status": "not_checked",
                    "errors": [],
                    "message": disabled_message,
                }
    else:
        for name, _collector, _message in public_html_sources:
            result["sources"][name] = {
                "status": "not_checked",
                "errors": [],
                "message": "Skipped by --craigslist-only.",
            }

    for name, loader in extra_sources:
        try:
            rows = loader()
            unique = {row["key"]: row for row in rows}
            kept = []
            for row in unique.values():
                if _already_seen(store, row, include_all):
                    continue
                classification = classify_listing(row, near_misses=near_misses)
                classification = classify_with_llm(http, cfg, row, classification)
                apply_classification(row, classification)
                if classification.status == "rejected" and not include_all:
                    result["rejected"].append(row)
                else:
                    kept.append(row)
                    result["candidates"].append(row)
                if not dry_run:
                    store.upsert_listing(row, started)
            result["sources"][name] = {"status": "ok", "errors": [], "results": len(unique)}
        except Unavailable as exc:
            result["sources"][name] = {"status": "unavailable", "errors": [str(exc)]}
        except Exception as exc:
            result["sources"][name] = {"status": "failed", "errors": [str(exc)]}

    for name, collector in html_collectors:
        try:
            found, status = collector(http, cfg)
            unique_count = 0
            for row in found.values():
                unique_count += 1
                potential = row.pop("_potential", True)
                text = (row.get("title") or "") + " " + (row.get("description") or "")
                if not potential or not RELEVANT.search(text):
                    continue
                dist = row.get("distance_miles")
                if dist is not None and dist > radius:
                    if include_wider and dist <= wider:
                        pass
                    else:
                        continue
                if dist is None:
                    row["location_warning"] = "Exact distance unknown; open the listing to verify location."
                if _already_seen(store, row, include_all):
                    skipped += 1
                    continue
                classification = classify_listing(row, near_misses=near_misses)
                classification = classify_with_llm(http, cfg, row, classification)
                apply_classification(row, classification)
                if classification.status == "rejected" and not include_all:
                    result["rejected"].append(row)
                elif dist is not None and dist > radius and include_wider and dist <= wider:
                    result["outside_radius_candidates"].append(row)
                else:
                    result["candidates"].append(row)
                if not dry_run:
                    store.upsert_listing(row, started)
            status["results"] = unique_count
            result["sources"][name] = status
        except Unavailable as exc:
            result["sources"][name] = {"status": "unavailable", "errors": [str(exc)]}
        except Exception as exc:
            result["sources"][name] = {"status": "failed", "errors": [str(exc)]}

    result["skipped_seen"] = skipped

    alert_on = set((cfg.section("classify").get("alert_on") or ["match"]))
    fresh = [c for c in result["candidates"] if c.get("status") in alert_on]
    # Optional silent baseline: when FPH_SEED_FIRST_RUN is set and the listing
    # history is empty (first run, or the saved history was lost), record what is
    # already posted without sending alerts, so old listings do not flood the phone.
    seed_requested = (os.environ.get("FPH_SEED_FIRST_RUN") or "").strip().lower() in {"1", "true", "yes", "on"}
    seeding = seed_requested and not dry_run and store.stats()["runs"] == 0
    result["seeded_silently"] = seeding
    if seeding:
        result["alerts"] = []
        result["seed_suppressed_alerts"] = len(fresh)
    elif not dry_run and fresh:
        result["alerts"] = notify_matches(http, cfg, fresh)
        for item in ([] if seeding else fresh):
            try:
                create_issue(http, cfg, item)
            except Exception as exc:
                result.setdefault("export_errors", []).append(f"github: {exc}")
        try:
            sheet_status = append_sheet(cfg, [] if seeding else fresh)
            result["sheets"] = sheet_status
        except Exception as exc:
            result.setdefault("export_errors", []).append(f"sheets: {exc}")

    failed = [k for k, v in result["sources"].items() if v.get("status") in {"failed", "partial"}]
    unavailable = [k for k, v in result["sources"].items() if v.get("status") == "unavailable"]
    result["failed_sources"] = failed
    result["unavailable_sources"] = unavailable
    craigslist_ok = result["sources"].get("craigslist", {}).get("status") in {"ok", "not_checked"}
    result["complete"] = craigslist_ok and not failed
    finished = now_iso(cfg.location.timezone)
    result["finished_at"] = finished

    out_path = cfg.data_dir / ("near_misses.json" if near_misses else "candidates.json")
    atomic_json(out_path, result)
    if not dry_run:
        store.record_run(started, finished, bool(result["complete"]), {
            "checked_at": started,
            "candidates": len(result["candidates"]),
            "failed_sources": failed,
            "unavailable_sources": unavailable,
            "complete": result["complete"],
        })
        try:
            upload_drive(cfg, out_path)
        except Exception as exc:
            result.setdefault("export_errors", []).append(f"drive: {exc}")
        try:
            firestore_write_run(cfg, result)
        except Exception as exc:
            result.setdefault("export_errors", []).append(f"firestore: {exc}")
        try:
            gcs_upload_state(cfg, cfg.sqlite_path)
        except Exception as exc:
            result.setdefault("export_errors", []).append(f"gcs: {exc}")
    store.close()

    code = 0
    cl = result["sources"].get("craigslist") or {}
    if cl.get("status") not in {"ok", "not_checked"}:
        code = 2
    elif strict and (failed or unavailable):
        code = 3
    return result, code
