import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from free_piano_hunter.sources.craigslist import collect_craigslist, split_terms

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "craigslist_search.json").read_text())


def test_split_terms_one_query_per_term():
    terms = ["piano", "keyboard", "digital piano", "piano|weighted", " Piano ", ""]
    assert split_terms(terms) == ["piano", "keyboard", "digital piano", "weighted"]


class FakeHTTP:
    blocked: set = set()

    def __init__(self):
        self.queries = []

    def get(self, source, url, headers=None, binary_path=None):
        params = parse_qs(urlparse(url).query)
        query = params.get("query", [None])[0]
        category = params["searchPath"][0]
        self.queries.append((category, query))
        payload = json.loads(json.dumps(FIXTURE))
        payload["data"]["categoryAbbr"] = category
        # The joined query is the bug: many "|"-joined terms return nothing.
        if query and "|" in query:
            payload["data"]["items"] = []
        elif query not in (None, "piano", "keyboard"):
            payload["data"]["items"] = []
        return {"status": 200, "body": json.dumps(payload)}


def test_collect_splits_terms_and_dedupes(cfg):
    http = FakeHTTP()
    collected, status = collect_craigslist(http, cfg)
    assert status["status"] == "ok"
    assert all(q is None or "|" not in q for _c, q in http.queries)
    term_queries = [q for _c, q in http.queries if q is not None]
    assert "piano" in term_queries and "keyboard" in term_queries
    assert len(term_queries) == 3 * len(split_terms(cfg.terms))
    # The same posting is returned by several queries but kept once.
    assert list(collected) == ["craigslist:7000012345"]
    assert status["unique_results"] == 1
