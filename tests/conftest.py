from __future__ import annotations

from pathlib import Path

import pytest

from free_piano_hunter.config import load_config


@pytest.fixture
def example_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    src = Path(__file__).resolve().parents[1] / "config.example.toml"
    dest = tmp_path / "config.toml"
    text = src.read_text(encoding="utf-8").replace('zip = "YOUR_ZIP"', 'zip = "12345"')
    text = text.replace("lat = 0.0", "lat = 40.0").replace("lon = 0.0", "lon = -100.0")
    dest.write_text(text, encoding="utf-8")
    monkeypatch.setenv("FPH_CONFIG", str(dest))
    monkeypatch.setenv("FPH_DATA_DIR", str(tmp_path / "data"))
    return dest


@pytest.fixture
def cfg(example_config: Path):
    return load_config(example_config)
