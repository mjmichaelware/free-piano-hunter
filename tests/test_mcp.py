from free_piano_hunter.mcp_server import handle_message


def test_initialize_and_list_tools():
    init = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test"}},
        }
    )
    assert init["result"]["serverInfo"]["name"] == "free-piano-hunter"
    listed = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in listed["result"]["tools"]}
    assert names == {"scan", "list_candidates", "mark_listing", "show_status"}


def test_mark_and_status(example_config, monkeypatch):
    monkeypatch.setenv("FPH_ZIP", "12345")
    marked = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "mark_listing",
                "arguments": {"key": "craigslist:1", "status": "rejected", "reason": "acoustic"},
            },
        }
    )
    assert marked["result"]["isError"] is False
    status = handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "show_status", "arguments": {}},
        }
    )
    assert "stats" in status["result"]["content"][0]["text"]
