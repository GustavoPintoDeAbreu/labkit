"""Listings and a user's comments through his Chrome (labkit.reddit 0.23.0: fetch_listing,
fetch_user_comments, read_listing). Reddit refuses the lab's logged-out feed reads since
~2026-11-17, so lab-assistant's reddit_feed and its feed-picked drafts found nothing. The pages
below are synthetic, shaped like old.reddit's (data-* attributes on each row's div.thing)."""
import httpx
import pytest

from labkit import reddit
from labkit.reddit import (PostUnreadable, RedditBlocked, fetch_listing, fetch_user_comments,
                           listing_page_url, parse_listing_page, parse_user_comments_page)

LISTING = """<html><body><div id="siteTable" class="sitetable linklisting">
<div class="thing id-t3_ad promoted link" data-type="link" data-fullname="t3_ad" data-promoted="true"
     data-permalink="/r/x/comments/ad/"><a class="title">Buy this</a></div>
<div class="thing id-t3_aaa111 odd link" data-fullname="t3_aaa111" data-type="link" data-author="alice"
     data-subreddit="LocalLLaMA" data-timestamp="1797619068000" data-url="https://example.com/news.html"
     data-permalink="/r/LocalLLaMA/comments/aaa111/gpu_news/" data-rank="1" data-promoted="false">
  <p class="title"><a class="title may-blank loggedin " href="https://example.com/news.html">GPU news &amp; prices</a></p>
  <p class="tagline">submitted <time datetime="2026-12-18T10:00:00+00:00">2 hours ago</time></p>
</div>
<div class=" thing id-t3_bbb222 even link self" data-fullname="t3_bbb222" data-type="link" data-author="bob"
     data-subreddit="LocalLLaMA" data-timestamp="1797615007000"
     data-url="/r/LocalLLaMA/comments/bbb222/a_new_runtime/" data-permalink="/r/LocalLLaMA/comments/bbb222/a_new_runtime/"
     data-rank="2" data-promoted="false">
  <p class="title"><a class="title may-blank" href="/r/LocalLLaMA/comments/bbb222/a_new_runtime/">A new
     runtime</a></p><div class="expando"><div class="md"><p>body not on listing pages</p></div></div>
</div>
<div class="thing id-t3_ccc333 odd link" data-fullname="t3_ccc333" data-type="link" data-author="carol"
     data-subreddit="pics" data-timestamp="1797610000000" data-url="https://i.redd.it/abc.jpeg"
     data-permalink="/r/pics/comments/ccc333/a_photo/" data-rank="3">
  <p class="title"><a class="title" href="https://i.redd.it/abc.jpeg">A photo</a></p>
</div>
</div></body></html>"""

COMMENTS = """<html><body><div id="siteTable" class="sitetable nestedlisting">
<div class="thing id-t1_c1 odd comment" data-fullname="t1_c1" data-type="comment" data-subreddit="motorcycles"
     data-author="someone" data-permalink="/r/motorcycles/comments/p1/going_to_europe/c1/">
  <p class="parent"><a href="https://i.redd.it/x.jpeg" class="title">Going to Europe changed my view</a> by
     <a href="https://old.reddit.com/user/op" class="author">op</a></p>
  <div class="entry"><p class="tagline"><time datetime="2026-12-17T15:28:44+00:00">yesterday</time></p>
  <form class="usertext"><div class="usertext-body"><div class="md"><p>Lane splitting &amp; filtering are <a href="https://example.com/rules">legal there</a>.</p></div></div></form></div>
</div>
<div class="thing id-t1_c2 even comment" data-fullname="t1_c2" data-type="comment" data-subreddit="LocalLLaMA"
     data-author="someone" data-permalink="/r/LocalLLaMA/comments/p2/kv_cache/c2/">
  <p class="parent"><a href="/r/LocalLLaMA/comments/p2/kv_cache/" class="title">KV cache in RAM?</a></p>
  <div class="entry"><time datetime="2026-12-16T09:00:00+00:00">2 days ago</time>
  <div class="md"><p>Try a smaller context first.</p></div></div>
</div>
</div></body></html>"""

EMPTY = '<html><body><div id="siteTable" class="sitetable linklisting"></div><p>there doesn\'t seem to be anything here</p></body></html>'
LOGIN = "<html><body><h1>Log in to Reddit</h1></body></html>"


def test_a_listing_page_parses_like_the_feed():
    posts = parse_listing_page(LISTING)
    assert [p.id for p in posts] == ["t3_aaa111", "t3_bbb222", "t3_ccc333"], "the ad is left out"
    a, b, c = posts
    assert [p.rank for p in posts] == [1, 2, 3]
    assert a.title == "GPU news & prices" and a.author == "alice" and a.subreddit == "LocalLLaMA"
    assert a.permalink == "https://www.reddit.com/r/LocalLLaMA/comments/aaa111/gpu_news/"
    assert (a.kind, a.link_url) == ("link", "https://example.com/news.html")
    assert (b.kind, b.link_url, b.title, b.selftext) == ("self", None, "A new runtime", "")
    assert c.kind == "image"
    assert a.published.startswith("2026-12-")


def test_an_empty_listing_is_empty_and_a_login_page_is_unreadable():
    assert parse_listing_page(EMPTY) == []
    with pytest.raises(PostUnreadable, match="no Reddit listing"):
        parse_listing_page(LOGIN)


def test_a_user_comments_page_parses_like_the_feed():
    got = parse_user_comments_page(COMMENTS)
    assert [c.permalink.rstrip("/").rsplit("/", 1)[-1] for c in got] == ["c1", "c2"]
    first = got[0]
    assert first.subreddit == "motorcycles" and first.post_title == "Going to Europe changed my view"
    assert first.text == "Lane splitting & filtering are legal there."
    assert first.published == "2026-12-17T15:28:44+00:00"
    assert got[1].text == "Try a smaller context first."


def test_listing_page_urls():
    assert listing_page_url({"subreddits": ["A", "B"]}, "hot", limit=25) == "https://old.reddit.com/r/A+B/hot/?limit=25"
    assert listing_page_url({"multi": {"user": "u1", "name": "ai"}}, "top", "week", 10) == \
        "https://old.reddit.com/user/u1/m/ai/top/?limit=10&t=week"
    with pytest.raises(ValueError):
        listing_page_url({"subreddits": ["A"]}, "best")


def _no_feeds():
    return httpx.Client(base_url="https://www.reddit.com",
                        transport=httpx.MockTransport(lambda req: pytest.fail(f"feed read: {req.url}")))


def test_fetch_listing_reads_chrome_first_and_never_touches_the_feeds(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://lab-browser.test/mcp")
    asked = []
    monkeypatch.setattr(reddit, "read_page_via_chrome", lambda url, **kw: asked.append(url) or LISTING)
    posts = fetch_listing({"subreddits": ["LocalLLaMA"]}, user_agent="t", limit=2, client=_no_feeds())
    assert [p.id for p in posts] == ["t3_aaa111", "t3_bbb222"]
    assert asked == ["https://old.reddit.com/r/LocalLLaMA/hot/?limit=2"]


def test_fetch_user_comments_reads_chrome_first(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://lab-browser.test/mcp")
    asked = []
    monkeypatch.setattr(reddit, "read_page_via_chrome", lambda url, **kw: asked.append(url) or COMMENTS)
    got = fetch_user_comments("u/someone", user_agent="t", limit=100, client=_no_feeds())
    assert len(got) == 2 and asked == ["https://old.reddit.com/user/someone/comments/?limit=100"]
    with pytest.raises(ValueError):
        fetch_user_comments("../evil", user_agent="t")


def test_chrome_down_falls_back_to_the_feeds_and_says_both(monkeypatch):
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://lab-browser.test/mcp")

    def down(url, **kw):
        raise PostUnreadable("lab-browser did not answer (ConnectError)")
    monkeypatch.setattr(reddit, "read_page_via_chrome", down)
    feeds = httpx.Client(base_url="https://www.reddit.com",
                         transport=httpx.MockTransport(lambda req: httpx.Response(403)))
    with pytest.raises(RedditBlocked) as e:
        fetch_listing({"subreddits": ["x"]}, user_agent="t", client=feeds)
    assert "his Chrome could not read it either: lab-browser did not answer" in str(e.value)
    with pytest.raises(RedditBlocked, match="his Chrome could not read it either"):
        fetch_user_comments("someone", user_agent="t", client=feeds)


def test_chrome_off_reads_the_feeds_only(monkeypatch):
    monkeypatch.setattr(reddit, "read_page_via_chrome", lambda url, **kw: pytest.fail("chrome asked"))
    feeds = httpx.Client(base_url="https://www.reddit.com",
                         transport=httpx.MockTransport(lambda req: httpx.Response(403)))
    with pytest.raises(RedditBlocked):                     # conftest sets LAB_BROWSER_MCP=0
        fetch_listing({"subreddits": ["x"]}, user_agent="t", client=feeds)
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://lab-browser.test/mcp")
    with pytest.raises(RedditBlocked):
        fetch_listing({"subreddits": ["x"]}, user_agent="t", client=feeds, browser=False)


def test_reddit_mcp_read_listing_reads_chrome_first(monkeypatch, tmp_path):
    """Before 0.23.0 read_listing read the feeds only: reddit_feed answered 'could not read' (2026-12-18)."""
    from labkit import reddit_mcp
    monkeypatch.setattr(reddit, "LAB_BROWSER_MCP", "http://lab-browser.test/mcp")
    monkeypatch.setattr(reddit, "read_page_via_chrome", lambda url, **kw: LISTING)

    class NoFeeds:
        def listing(self, *a, **kw):
            pytest.fail("the feeds were read")
    text = reddit_mcp.read_listing("r/LocalLLaMA", "hot", 5, rss=NoFeeds(), cache_dir=tmp_path, now=lambda: 0)
    assert text.startswith("# r/LocalLLaMA — hot (3 posts)")
    assert "GPU news & prices — r/LocalLLaMA, u/alice, link" in text
