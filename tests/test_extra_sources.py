from pathlib import Path

from free_piano_hunter.classify import classify_listing
from free_piano_hunter.scan import run_scan
from free_piano_hunter.sources.nextdoor import nextdoor_urls, parse_nextdoor
from free_piano_hunter.sources.offerup import offerup_urls, parse_offerup
from free_piano_hunter.sources.trashnothing import parse_trashnothing, trashnothing_urls

FIXTURES = Path(__file__).parent / "fixtures"


def test_offerup_urls_use_city_slug():
    urls = offerup_urls("example-city-st")
    assert all("/in/example-city-st" in url for url in urls)
    assert all("YOUR_CITY" not in url for url in urls)


def test_parse_offerup_fixture():
    body = (FIXTURES / "offerup_search.html").read_text(encoding="utf-8")
    rows = parse_offerup(body, "https://offerup.com/c/musical-instruments/in/example-city-st")
    assert len(rows) == 2
    piano = next(row for row in rows if row["id"] == "111")
    assert piano["free_confirmed"] is True
    assert piano["key"] == "offerup:111"
    assert piano["_potential"] is True
    sofa = next(row for row in rows if row["id"] == "222")
    assert sofa["_potential"] is False


def test_trashnothing_urls_use_group_slug():
    urls = trashnothing_urls("example-freecycle")
    assert urls[0] == "https://trashnothing.com/example-freecycle/browse"
    assert any("search=piano" in url for url in urls)


def test_parse_trashnothing_fixture(cfg):
    body = (FIXTURES / "trashnothing_browse.html").read_text(encoding="utf-8")
    rows = parse_trashnothing(body, "https://trashnothing.com/example-freecycle/browse", cfg)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "555001"
    assert row["free_confirmed"] is True
    assert "Privia" in row["title"]
    assert row["distance_miles"] == 0
    result = classify_listing(row)
    assert result.status == "match"


def test_nextdoor_urls_use_city_slug():
    urls = nextdoor_urls("example-city--st")
    assert urls[0].endswith("/marketplace/example-city--st/free/musical-instruments/")


def test_parse_nextdoor_fixture():
    body = (FIXTURES / "nextdoor_free.html").read_text(encoding="utf-8")
    rows = parse_nextdoor(body, "https://nextdoor.com/marketplace/example-city--st/free/")
    piano = next(row for row in rows if "FP-10" in row["title"])
    assert piano["free_confirmed"] is True
    assert piano["location"] == "Example City"
    result = classify_listing(piano)
    assert result.status == "match"


class FixtureHTTP:
    def __init__(self, mapping):
        self.mapping = mapping
        self.blocked = set()

    def get(self, source, url, **kwargs):
        for needle, body in self.mapping.items():
            if needle in url:
                return {"status": 200, "url": url, "body": body}
        raise AssertionError(f"unexpected URL {url}")


def test_scan_optional_html_sources_without_network(cfg, monkeypatch):
    cfg.raw["sources"]["craigslist"] = False
    cfg.raw["sources"]["offerup"] = True
    cfg.raw["sources"]["trashnothing"] = True
    cfg.raw["sources"]["nextdoor"] = True
    cfg.location.city_slug = "example-city-st"
    cfg.location.offerup_city = "example-city-st"
    cfg.location.trashnothing_group = "example-freecycle"
    cfg.location.nextdoor_city = "example-city--st"
    cfg.raw["location"]["geocode_zip"] = False
    mapping = {
        "offerup.com": (FIXTURES / "offerup_search.html").read_text(encoding="utf-8"),
        "trashnothing.com": (FIXTURES / "trashnothing_browse.html").read_text(encoding="utf-8"),
        "nextdoor.com": (FIXTURES / "nextdoor_free.html").read_text(encoding="utf-8"),
    }
    monkeypatch.setattr("free_piano_hunter.scan.HTTP", lambda **kwargs: FixtureHTTP(mapping))
    result, code = run_scan(cfg, dry_run=True)
    assert code == 0
    titles = " ".join(item["title"] for item in result["candidates"])
    assert "P-125" in titles
    assert "Privia" in titles
    assert "FP-10" in titles
    assert result["sources"]["offerup"]["status"] == "ok"
    assert result["sources"]["trashnothing"]["status"] == "ok"
    assert result["sources"]["nextdoor"]["status"] == "ok"


def test_rejects_toy_keyboard():
    result = classify_listing(
        {
            "title": "Free toy keyboard",
            "description": "Kids piano with mini keys",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "rejected"
