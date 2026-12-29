from free_piano_hunter.notify.channels import alert_body, alert_title, send_all


class DummyHTTP:
    def __init__(self):
        self.calls = []

    def request(self, *args, **kwargs):
        self.calls.append(("request", args, kwargs))
        return {"status": 200, "body": "ok", "url": args[1] if len(args) > 1 else ""}

    def post_json(self, *args, **kwargs):
        self.calls.append(("post_json", args, kwargs))
        return {"status": 200, "body": "{}", "url": args[1]}

    def post_form(self, *args, **kwargs):
        self.calls.append(("post_form", args, kwargs))
        return {"status": 200, "body": "{}", "url": args[1]}


def test_alert_text():
    item = {
        "title": "Yamaha P-125",
        "status": "match",
        "score": 90,
        "matched_model": "Yamaha P-125",
        "url": "https://example.com/listing",
        "distance_miles": 2.1,
        "classification": {"keys": 88, "action": "GHS"},
    }
    assert "Yamaha P-125" in alert_title(item)
    assert "2.1 miles" in alert_body(item)


def test_alerts_skipped_when_disabled(cfg):
    http = DummyHTTP()
    result = send_all(http, cfg, {"title": "x", "status": "match", "url": "https://example.com"})
    assert result["ntfy"] == "skipped"
    assert http.calls == []


def test_ntfy_high_priority_with_photo_and_click(cfg):
    cfg.raw["alerts"]["ntfy"]["enabled"] = True
    cfg.raw["alerts"]["ntfy"]["topic"] = "test-topic"
    http = DummyHTTP()
    item = {
        "title": "Yamaha P-125",
        "status": "match",
        "score": 90,
        "url": "https://example.com/listing",
        "image_urls": ["https://example.com/photo.jpg"],
        "matched_model": "Yamaha P-125",
    }
    from free_piano_hunter.notify.channels import send_ntfy

    assert send_ntfy(http, cfg, item) == "sent"
    headers = http.calls[0][2]["headers"]
    assert headers["Priority"] == "high"
    assert headers["Click"] == "https://example.com/listing"
    assert headers["Attach"] == "https://example.com/photo.jpg"
