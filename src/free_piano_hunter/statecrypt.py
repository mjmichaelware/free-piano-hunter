"""Encrypt listing history for private GitHub Actions cache storage."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from free_piano_hunter.errors import HunterError

ENC_NAME = "hunter.db.enc"


def state_key() -> str:
    key = (os.environ.get("FPH_STATE_KEY") or "").strip()
    if not key:
        raise HunterError("Set FPH_STATE_KEY to encrypt listing history")
    return key


def _openssl() -> str:
    path = shutil.which("openssl")
    if not path:
        raise HunterError("openssl is required to encrypt listing history")
    return path


def encrypt_state(db_path: Path, enc_path: Path | None = None) -> Path:
    db_path = Path(db_path)
    enc_path = Path(enc_path) if enc_path else db_path.with_name(ENC_NAME)
    if not db_path.exists():
        raise HunterError(f"No listing database at {db_path}")
    enc_path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["FPH_STATE_KEY"] = state_key()
    subprocess.run(
        [
            _openssl(),
            "enc",
            "-aes-256-cbc",
            "-pbkdf2",
            "-salt",
            "-in",
            str(db_path),
            "-out",
            str(enc_path),
            "-pass",
            "env:FPH_STATE_KEY",
        ],
        check=True,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    return enc_path


def decrypt_state(enc_path: Path, db_path: Path | None = None) -> Path:
    enc_path = Path(enc_path)
    db_path = Path(db_path) if db_path else enc_path.with_name("hunter.db")
    if not enc_path.exists():
        raise HunterError(f"No encrypted listing history at {enc_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["FPH_STATE_KEY"] = state_key()
    try:
        subprocess.run(
            [
                _openssl(),
                "enc",
                "-d",
                "-aes-256-cbc",
                "-pbkdf2",
                "-in",
                str(enc_path),
                "-out",
                str(db_path),
                "-pass",
                "env:FPH_STATE_KEY",
            ],
            check=True,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as exc:
        if db_path.exists():
            db_path.unlink()
        raise HunterError("Could not decrypt listing history; check FPH_STATE_KEY") from exc
    return db_path
