import json
from pathlib import Path

from free_piano_hunter.sources.craigslist import decode, search_url


def test_search_url_uses_configured_zip():
    url = search_url("zip", "00000", "piano", 5)
    assert "postal=00000" in url
    assert "search_distance=5" in url
    assert "sapi.craigslist.org" in url


def test_decode_fixture(cfg):
    payload = json.loads((Path(__file__).parent / "fixtures" / "craigslist_search.json").read_text())
    rows, data = decode(payload, "zip", cfg)
    assert data["categoryAbbr"] == "zip"
    assert len(rows) == 1
    row = rows[0]
    assert row["title"].startswith("Yamaha P-125")
    assert row["free_confirmed"] is True
    assert row["key"].startswith("craigslist:")
    assert row["distance_miles"] == 0
    assert "images.craigslist.org" in row["image_urls"][0]
