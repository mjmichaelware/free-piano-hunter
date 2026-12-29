from free_piano_hunter.scan import run_scan


def test_scan_uses_json_source_without_network(cfg, monkeypatch, tmp_path):
    listings = tmp_path / "listings.json"
    listings.write_text(
        """
        {"listings":[
          {"id":"1","title":"Yamaha P-125 digital piano","description":"88 keys weighted free","price":0,"url":"https://example.com/1"},
          {"id":"2","title":"Free upright piano","description":"acoustic","price":0,"url":"https://example.com/2"}
        ]}
        """,
        encoding="utf-8",
    )
    cfg.raw["sources"]["craigslist"] = False
    cfg.raw["sources"]["json_file"] = str(listings)
    cfg.raw["location"]["geocode_zip"] = False

    def fail_http(*args, **kwargs):
        raise AssertionError("network should not be used")

    monkeypatch.setattr("free_piano_hunter.http.HTTP.get", fail_http)
    result, code = run_scan(cfg, craigslist_only=True, dry_run=True)
    assert code == 0
    titles = [c["title"] for c in result["candidates"]]
    assert any("P-125" in t for t in titles)
    rejected = [c["title"] for c in result["rejected"]]
    assert any("upright" in t.lower() for t in rejected)
