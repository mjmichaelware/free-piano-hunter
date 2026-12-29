from free_piano_hunter.store import Store


def test_mark_and_list(tmp_path):
    store = Store(tmp_path / "hunter.db")
    store.mark("craigslist:1", "match", "looks good", "2026-01-01T00:00:00+00:00")
    rows = store.list_listings(status="match")
    assert rows[0]["key"] == "craigslist:1"
    stats = store.stats()
    assert stats["listings"] == 1
    store.close()
