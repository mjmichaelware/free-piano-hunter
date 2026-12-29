from pathlib import Path

import pytest

from free_piano_hunter.config import load_config
from free_piano_hunter.errors import ConfigError


def test_placeholder_zip_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    src = Path(__file__).resolve().parents[1] / "config.example.toml"
    dest = tmp_path / "config.toml"
    dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.delenv("FPH_ZIP", raising=False)
    with pytest.raises(ConfigError):
        load_config(dest)


def test_env_overrides_zip(example_config: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FPH_ZIP", "12345")
    monkeypatch.setenv("FPH_RADIUS_MILES", "12")
    cfg = load_config(example_config)
    assert cfg.location.zip == "12345"
    assert cfg.location.radius_miles == 12


def test_example_has_no_real_home_location():
    text = (Path(__file__).resolve().parents[1] / "config.example.toml").read_text(encoding="utf-8")
    assert "YOUR_ZIP" in text
    assert "lat = 0.0" in text
