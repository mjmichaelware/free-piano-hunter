import json
from pathlib import Path

from free_piano_hunter.cli import main
from free_piano_hunter.privacy import public_scan_result, redact_text
from free_piano_hunter.statecrypt import decrypt_state, encrypt_state


def test_redact_text_hides_location_and_topic(cfg):
    cfg.raw["alerts"]["ntfy"]["topic"] = "private-piano-topic"
    text = "scan 12345 at 40.0,-100.0 topic private-piano-topic"
    hidden = redact_text(text, cfg=cfg)
    assert "12345" not in hidden
    assert "40.0" not in hidden
    assert "-100.0" not in hidden
    assert "private-piano-topic" not in hidden


def test_public_scan_result_drops_center(cfg):
    result = {
        "center": {"zip": "12345", "lat": 40.0, "lon": -100.0},
        "candidates": [{"title": "Yamaha P-125", "distance_miles": 2.1}],
        "alerts": [],
    }
    public = public_scan_result(result, cfg)
    dumped = json.dumps(public)
    assert "center" not in public
    assert "12345" not in dumped
    assert "40.0" not in dumped
    assert "-100.0" not in dumped
    assert public["candidates"][0]["title"] == "Yamaha P-125"


def test_scan_public_log_hides_secrets(example_config: Path, tmp_path: Path, monkeypatch, capsys):
    listings = tmp_path / "listings.json"
    listings.write_text(
        '{"listings":[{"id":"1","title":"Yamaha P-125 digital piano","description":"88 keys weighted free","price":0}]}',
        encoding="utf-8",
    )
    text = example_config.read_text(encoding="utf-8")
    text = text.replace('json_file = ""', f'json_file = "{listings}"')
    text = text.replace("craigslist = true", "craigslist = false")
    text = text.replace("geocode_zip = true", "geocode_zip = false")
    example_config.write_text(text, encoding="utf-8")
    monkeypatch.setenv("FPH_NTFY_TOPIC", "private-piano-topic")
    monkeypatch.setenv("FPH_PUBLIC_LOG", "1")
    code = main(["--config", str(example_config), "scan", "--craigslist-only", "--dry-run", "--public-log"])
    captured = capsys.readouterr()
    assert code == 0
    combined = captured.out + captured.err
    assert "12345" not in combined
    assert "40.0" not in combined
    assert "-100.0" not in combined
    assert "private-piano-topic" not in combined
    assert '"location": "[redacted]"' in captured.out


def test_state_encrypt_roundtrip(tmp_path: Path, monkeypatch):
    db = tmp_path / "hunter.db"
    db.write_bytes(b"seen-listings")
    monkeypatch.setenv("FPH_STATE_KEY", "unit-test-state-key")
    enc = encrypt_state(db)
    db.unlink()
    decrypt_state(enc, db)
    assert db.read_bytes() == b"seen-listings"
