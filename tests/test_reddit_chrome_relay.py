"""read_page_via_chrome through lab-browser's relay (labkit 0.24.0): the token header and the timeouts."""
import httpx
import pytest

from labkit import reddit
from labkit.reddit import PostUnreadable, read_page_via_chrome

DONE = {"result": {"structuredContent": {"result": {"status": "done", "text": "<html>ok</html>"}}}}
DONE_MCP24 = {"result": {"structuredContent": {"status": "done", "url": "https://old.reddit.com/r/x/", "text": "<html>ok24</html>"}}}


def client_seeing(seen, payload=DONE):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=payload)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_read_page_unwraps_mcp24_flat_structured_content(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://127.0.0.1:8305/mcp")
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP_TOKEN", "")
    seen = []
    assert read_page_via_chrome("https://old.reddit.com/r/x/", client=client_seeing(seen, DONE_MCP24)) == "<html>ok24</html>"


def test_the_relay_token_is_sent_when_set(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://relay.test/mcp")
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP_TOKEN", "s3cret")
    seen = []
    assert read_page_via_chrome("https://old.reddit.com/r/x/", client=client_seeing(seen)) == "<html>ok</html>"
    assert seen[0].headers["x-relay-token"] == "s3cret"
    assert str(seen[0].url) == "http://relay.test/mcp"


def test_no_token_header_on_the_pc(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://127.0.0.1:8305/mcp")
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP_TOKEN", "")
    seen = []
    read_page_via_chrome("https://old.reddit.com/r/x/", client=client_seeing(seen))
    assert "x-relay-token" not in seen[0].headers


def test_the_connect_timeout_is_short_and_the_read_one_honoured(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://relay.test/mcp")
    seen = []
    read_page_via_chrome("https://old.reddit.com/r/x/", client=client_seeing(seen), timeout=25)
    limits = seen[0].extensions["timeout"]
    assert limits["connect"] == reddit.CHROME_CONNECT_S and limits["read"] == 25


def test_a_pc_that_is_off_is_unreadable_not_a_hang(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://relay.test/mcp")
    def refused(request):
        raise httpx.ConnectTimeout("no route", request=request)
    with pytest.raises(PostUnreadable, match="did not answer"):
        read_page_via_chrome("https://old.reddit.com/r/x/",
                             client=httpx.Client(transport=httpx.MockTransport(refused)))
