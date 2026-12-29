from pathlib import Path

from free_piano_hunter.sources.email_ingest import listings_from_text, load_email_dir
from free_piano_hunter.sources.jsonfile import load_json_listings


def test_json_listings(cfg):
    path = Path(__file__).resolve().parents[1] / "examples" / "listings.json"
    rows = load_json_listings(path, cfg)
    assert len(rows) == 2
    assert rows[0]["title"].startswith("Yamaha")


def test_email_file(tmp_path: Path):
    src = Path(__file__).resolve().parents[1] / "examples" / "craigslist-alert.eml"
    dest = tmp_path / "alert.eml"
    dest.write_bytes(src.read_bytes())
    rows = load_email_dir(tmp_path)
    assert len(rows) == 1
    assert rows[0]["source"] == "craigslist"
    assert "craigslist.org" in rows[0]["url"]


def test_listings_from_text_extracts_ksl_and_facebook():
    text = """
    https://classifieds.ksl.com/listing/12345678
    https://www.facebook.com/marketplace/item/987654321
    """
    rows = listings_from_text(text, subject="alerts")
    sources = {r["source"] for r in rows}
    assert sources == {"ksl", "facebook"}
