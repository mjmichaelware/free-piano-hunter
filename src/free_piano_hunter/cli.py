"""Command-line interface for Free Piano Hunter."""

from __future__ import annotations

import argparse
import fcntl
import json
import sys
from pathlib import Path

from free_piano_hunter import __version__
from free_piano_hunter.classify import classify_listing
from free_piano_hunter.config import example_config_text, load_config
from free_piano_hunter.errors import ConfigError, HunterError
from free_piano_hunter.mcp_server import serve
from free_piano_hunter.privacy import public_log_enabled, public_scan_result, redact_text
from free_piano_hunter.scan import run_scan
from free_piano_hunter.schedule import run_forever
from free_piano_hunter.statecrypt import decrypt_state, encrypt_state
from free_piano_hunter.store import Store
from free_piano_hunter.timeutil import now_iso


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def cmd_init(args: argparse.Namespace) -> int:
    dest = Path(args.path).expanduser() if args.path else Path.cwd() / "config.toml"
    if dest.exists() and not args.force:
        print(f"{dest} already exists. Use --force to overwrite.", file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(example_config_text(), encoding="utf-8")
    data_dir = dest.parent / "data"
    data_dir.mkdir(exist_ok=True)
    print(f"Wrote {dest}")
    print("Edit location.zip (and lat/lon if you want) before scanning.")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    lock_path = cfg.data_dir / ".run.lock"
    with open(lock_path, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise HunterError("Another free-piano-hunter check is already running") from exc
        result, code = run_scan(
            cfg,
            include_all=args.all,
            photos=args.photos,
            include_wider=args.include_wider,
            near_misses=args.near_misses,
            craigslist_only=args.craigslist_only,
            strict=args.strict,
            dry_run=args.dry_run,
        )
    public = public_log_enabled(getattr(args, "public_log", False))
    _print(public_scan_result(result, cfg) if public else result)
    for name in result.get("failed_sources") or []:
        message = "SOURCE FAILURE [" + name + "]: " + " | ".join(result["sources"][name].get("errors") or [])
        print(redact_text(message, cfg=cfg) if public else message, file=sys.stderr)
    for name in result.get("unavailable_sources") or []:
        message = "SOURCE UNAVAILABLE [" + name + "]: " + " | ".join(result["sources"][name].get("errors") or [])
        print(redact_text(message, cfg=cfg) if public else message, file=sys.stderr)
    return code


def cmd_state_encrypt(args: argparse.Namespace) -> int:
    cfg = load_config(args.config, require_location=False)
    encrypt_state(cfg.sqlite_path)
    print(json.dumps({"encrypted": True}))
    return 0


def cmd_state_decrypt(args: argparse.Namespace) -> int:
    cfg = load_config(args.config, require_location=False)
    enc_path = cfg.sqlite_path.with_name("hunter.db.enc")
    if not enc_path.exists():
        print(json.dumps({"decrypted": False, "reason": "missing"}))
        return 0
    decrypt_state(enc_path, cfg.sqlite_path)
    print(json.dumps({"decrypted": True}))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    cfg = load_config(args.config, require_location=False)
    store = Store(cfg.sqlite_path)
    try:
        _print(store.list_listings(status=args.status, limit=args.limit))
    finally:
        store.close()
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    cfg = load_config(args.config, require_location=False)
    store = Store(cfg.sqlite_path)
    try:
        stamped = now_iso(cfg.location.timezone)
        for key in args.keys:
            store.mark(key, args.status, args.reason or "", stamped)
        _print({"marked": args.keys, "status": args.status})
    finally:
        store.close()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(args.config, require_location=False)
    store = Store(cfg.sqlite_path)
    try:
        _print(
            {
                "version": __version__,
                "config": str(cfg.path) if cfg.path else None,
                "sqlite": str(cfg.sqlite_path),
                "stats": store.stats(),
                "last_run": store.last_run(),
            }
        )
    finally:
        store.close()
    return 0


def cmd_classify(args: argparse.Namespace) -> int:
    item = {
        "title": args.title,
        "description": args.description or "",
        "price": args.price if args.paid else 0,
        "free_confirmed": not args.paid,
        "category": "sss" if args.paid else "zip",
    }
    _print(classify_listing(item, near_misses=args.near_misses).as_dict())
    return 0


def cmd_mcp(_args: argparse.Namespace) -> int:
    return serve()


def cmd_schedule(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    return run_forever(cfg)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="free-piano-hunter",
        description="Watch local classifieds for free weighted 88-key digital pianos.",
    )
    parser.add_argument("--version", action="version", version=f"free-piano-hunter {__version__}")
    parser.add_argument("--config", help="Path to config.toml")
    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="Write a local config.toml from the example")
    init.add_argument("--path", help="Destination path (default: ./config.toml)")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    scan = sub.add_parser("scan", help="Scan sources and print JSON results")
    scan.add_argument("--all", action="store_true", help="Include previously reviewed listings")
    scan.add_argument("--photos", action="store_true", help="Download up to two Craigslist photos")
    scan.add_argument("--include-wider", action="store_true", help="Also report free listings out to the wider radius")
    scan.add_argument("--near-misses", action="store_true", help="Search paid and wider-area listings")
    scan.add_argument("--craigslist-only", action="store_true")
    scan.add_argument("--strict", action="store_true", help="Exit 3 if optional sources fail or are unavailable")
    scan.add_argument("--dry-run", action="store_true", help="Do not write SQLite, alerts, or exports")
    scan.add_argument("--public-log", action="store_true", help="Redact ZIP, coordinates, and alert topics from stdout")
    scan.set_defaults(func=cmd_scan)

    seal = sub.add_parser("state-encrypt", help="Encrypt the SQLite listing history for private cache storage")
    seal.set_defaults(func=cmd_state_encrypt)

    unseal = sub.add_parser("state-decrypt", help="Decrypt cached listing history if hunter.db.enc is present")
    unseal.set_defaults(func=cmd_state_decrypt)

    listing = sub.add_parser("list", help="List stored listings")
    listing.add_argument("--status", choices=["match", "possible", "rejected", "near_miss"])
    listing.add_argument("--limit", type=int, default=50)
    listing.set_defaults(func=cmd_list)

    mark = sub.add_parser("mark", help="Mark reviewed listings")
    mark.add_argument("keys", nargs="+", metavar="SOURCE:ID")
    mark.add_argument("--status", required=True, choices=["match", "possible", "rejected", "near_miss"])
    mark.add_argument("--reason", default="")
    mark.set_defaults(func=cmd_mark)

    status = sub.add_parser("status", help="Show last run and database counts")
    status.set_defaults(func=cmd_status)

    classify = sub.add_parser("classify", help="Classify a title/description without scanning")
    classify.add_argument("title")
    classify.add_argument("--description", default="")
    classify.add_argument("--paid", action="store_true", help="Treat the listing as not free")
    classify.add_argument("--price", type=float, default=0)
    classify.add_argument("--near-misses", action="store_true")
    classify.set_defaults(func=cmd_classify)

    mcp = sub.add_parser("mcp", help="Run the MCP stdio server")
    mcp.set_defaults(func=cmd_mcp)

    schedule = sub.add_parser("schedule", help="Run scans on the configured daytime/night cadence")
    schedule.set_defaults(func=cmd_schedule)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except ConfigError as exc:
        message = f"CONFIG ERROR: {exc}"
        print(redact_text(message) if public_log_enabled() else message, file=sys.stderr)
        return 1
    except HunterError as exc:
        message = f"ERROR: {exc}"
        print(redact_text(message) if public_log_enabled() else message, file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
