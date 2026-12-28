# Scraping playbook: what worked on which site

Read this before adding or fixing a source that reads a website. `labkit.scrape`
is the code; this is what the lab learned using it. Dates matter: walls change.

## Rules

- **Never from the home IP.** Every read goes through the Evomi residential proxy
  (`ProxyFetcher` / `BrowserFetcher`). Without credentials a source is
  unavailable, not "try direct".
- **No hosted fetchers.** Jina Reader, cloud browsers and scraping APIs that fetch
  from their own servers bypass the proxy, its byte cap and its receipts. A paid
  scraping API is a deliberate exception, never a silent rung.
- **Budget by bytes.** A browser read costs 2-5 MB through the proxy. Block images,
  fonts and media (`block_resources`), allow-list hosts (`allow_hosts`), and cap
  MB per day per site.
- **Pace like a person.** Seconds between reads (`delay_s`), one session (one exit
  IP) per fetcher, a new session after a block.
- **Check the request before the wall.** A 403 on a plain HTTP read is not always a
  block: on 2026-12-28 PCComponentes' search page answered 403 to httpx without a
  User-Agent and 200 to the same request with one, through the same Evomi session.
  `ProxyFetcher` sends `DEFAULT_HEADERS` (Chrome/129); a custom `headers=` that
  drops it, or a hand-rolled client, loses it. Compare the two before climbing.

## The ladder: cheapest first, climb only when blocked

1. **Plain HTTP** (`ProxyFetcher`, httpx). Most public JSON APIs and server-rendered
   pages.
2. **Headed Chromium on Xvfb** (`BrowserFetcher`, Playwright). Headless is detected
   far more often than headed; run `xvfb-run` in the container.
3. **Patchright** (`engine="patchright"`, `labkit[stealth]`). Patched Chromium for
   Cloudflare.
4. **Camoufox** (Firefox fork, `headless="virtual"`, `geoip=True`). Not in labkit
   yet; it was probed in a throwaway container. A different engine beats a
   different wall.
5. **Capture the site's own data call** (`capture="<url part>"`). A single-page app
   loads its data after the page. Reading that JSON is cheaper and more stable
   than parsing the DOM.

## Check that the page is real

The Frankensurf benchmark (r/webscraping, 2026-10) found that most failures
weren't blocks. They were HTTP 200 pages with a header and footer and no results.

- A search page must have results, and a product page must have a price. A 200 is
  not success. Classify known-bad pages: challenge, homepage redirect, empty shell,
  promo carousel.
- Some sites ignore the search parameter and show their default feed. Check that
  the results mention what was asked.
- Every wall has a different winner. Record which rung won per site, as below.
- Fresh Ubuntu 24.04 forbids Chrome's sandbox by default, so the browser dies at
  launch. Test on a clean machine.

## Identify the wall before climbing it

`labkit.scrape.block_vendor` names the vendor from the refusal's own body and headers
(cloudflare, datadome, akamai). Run it on the refused page and record the name before
choosing a rung: the Idealista row spent two months guessing between Cloudflare and
DataDome, and the answer was on the page the whole time.

For a wall `block_vendor` does not know, the field guide is [FuckCaptcha]
(r/webscraping, 2026-10, CC0): 41 challenge types, each with how to identify it from
headers, cookies, scripts and DOM hooks, open-source approaches first and paid APIs
only as a documented fallback. Browse it at <https://vsmutok.github.io/FuckCaptcha/>.

[FuckCaptcha]: https://github.com/vsmutok/FuckCaptcha

### A request-based Cloudflare solver: tried 2026-12-28, it does not work

[cfsolve] solves Turnstile widgets and Cloudflare challenge pages in Rust with no
browser. Its upstream was **archived 2026-12-22, "no longer maintained"**; the only
living copy is the Python fork [cfsolve-python] (MIT, v0.1.5), which `labkit vet`
marks *caution* (the repository was 29 days old). PyPI ships **x86_64 wheels and no
sdist**, so it cannot run on the Pi, where every scraper in the lab runs.

Through Evomi PT exits, one read each:

| Target | Rung 0 (httpx) | cfsolve 0.1.5 |
|---|---|---|
| Idealista search (a real Cloudflare challenge) | 403, `cf-mitigated: challenge` | `UnsupportedError: the script installs no program runner`, with **both** bundled profiles |
| PCComponentes search | 403 without a User-Agent, 200 with one | nothing to solve: no challenge in the page it was served |
| easyJet deeplink | 200 (Akamai) | out of scope: not Cloudflare |
| a Turnstile widget test page (zerocaptcha.io) | 200 | `UnsupportedError: the script installs no program runner` |

Not a rung, and not worth re-trying until its fork ships a new engine. Two things to
know if it ever is: it **ignores a proxy scheme it does not recognise and fetches
directly** — the home IP — so a proxy URL must be validated before it is handed over;
and a `cf_clearance` is bound to the exit IP *and* the User-Agent, so reusing one
means the same Evomi session *and* the profile's own UA, not `DEFAULT_HEADERS`.

[cfsolve]: https://github.com/chris124567/cfsolve
[cfsolve-python]: https://github.com/iqbalmh18/cfsolve-python

## Per site

| Site | Wall | What works | Learned |
|---|---|---|---|
| KuantoKusta | Akamai | headed Chromium on Xvfb; httpx and headless are refused | 2026-10-07 |
| Idealista | Cloudflare "Just a moment" to httpx and Playwright since 2026-10; since 2026-12-18 19:15 every search is refused to Patchright too ("blocked"). The vendor is Cloudflare, not DataDome: the refused page carries `cf-mitigated: challenge`, "Just a moment" and challenges.cloudflare.com, and no DataDome marker (2026-12-28; dd.idealista.pt is a script host, not the wall) | **nothing yet.** Patchright headed Chromium on Xvfb through Evomi PT exits (`allow_hosts` www.idealista.pt, dd.idealista.pt, challenges.cloudflare.com; about 105 KB a page), a blocked zone retried on a new session after 20 s then 60 s (house-hunt `run.BROWSER_RETRY_PAUSE_S`) plus catch-up runs, read all four zones from 2026-10-11 to 2026-12-18; since then 10 passes in a row (2 catch-up runs among them) lose all 4 searches. The refused page is 5 KB and 0.4 s (2026-12-28) | 2026-12-28 |
| TAP (booking engine) | Angular app | Patchright + `capture="bfm/rest/booking/availability/search"` on the `booking.flytap.com/booking/flights/deeplink` URL, about 5 MB a read | 2026-10-15 |
| easyJet | Akamai, pages and data API | **nothing yet.** httpx 403; Patchright 403 even after a homepage warm-up; Evomi Scraper API (browser mode) ends in Access Denied; Camoufox reaches "Pick Flights", but `POST /funnel/api/query` (the fares) gets 403; Shard Browser (closed-source Chromium) is refused at the deeplink | 2026-10-16 |
| AliExpress | browser-rendered product pages | search data in `_init_data_` JSON; product pages skipped | 2026-10-07 |
| OLX Portugal | refuses plain clients | headed browser fetching only the served document (price-scout `OlxBrowser`); the data is `window.__PRERENDERED_STATE__` | 2026-10 |
| PCComponentes (pccomponentes.pt) | 403 from Cloudflare: httpx and its search (`/buscar/?query=`) refused since 2026-10-21; since 2026-12-18 15:15 the category pages in the headed browser too; by 2026-12-23 the wall is identified as Cloudflare (labkit `block_vendor` on the refused page; labwatch "blocked 403 (cloudflare)", 4 runs in a row). On 2026-12-28 the same search answered 403 to httpx **without a User-Agent** and 200 to the same request **with one**, through one Evomi session | **nothing yet for the category pages.** Headed Chromium on Xvfb through Evomi read the category pages (data in `window.__staticRouterHydrationData`) with one retry on a new session after the usual first-page 403 (price-scout `run.RETRY_BLOCKED`) from 2026-10-21 to 2026-12-18. The climb so far, from the Pi through Evomi PT exits: a new proxy session on each retry plus a warm-up on the home page (price-scout `run.WARM_UP`, `BrowserFetcher.renew`) is still refused, 403 on every pass since 2026-12-20 08:15 (20 passes by 2026-12-21; labwatch has shown "Price source down: PCComponentes" since 2026-12-22 10:15, 25 passes). Patchright (in price-scout's image since its PR #28), the category page's own data call and Evomi ES exits have not run on the Pi yet: `pricescout.probe_pcc --rung 2,3 --country PT,ES` is next, and its results go to the "PCComponentes climb, Dec 2026" table in price-scout's docs/agent/sources.md; the bytes and seconds of a refused read were not recorded. **2026-12-28, the search page reads on rung 1:** httpx through Evomi PT with a browser User-Agent returns 200, 86 KB, 1.5 s, with real DDR5 6000 results and `window.__staticRouterHydrationData` in the document (title "Buscar"); without the User-Agent the same read is 403 in 0.5 s | 2026-12-28 |

Still untried on easyJet: a longer warm-up on one session, other exit countries,
and a logged-in session. Shard Browser (ShardX, Linux x64 only) needs `unzip` and
`--no-sandbox` in a container and takes SOCKS5 proxies (Evomi port 1002).

Being climbed on PCComponentes (price-scout, 2026-12-19, updated 2026-12-23), one
step at a time from the Pi through Evomi at a polite pace. The wall is Cloudflare:
by 2026-12-23 the refused pages carry its marks (labkit `block_vendor`, 4 runs in
a row). Done: a new proxy session on each retry plus a warm-up on the home page;
still 403 (see the row above). But on 2026-12-28 the search page was read by rung 1
from the PC — httpx through Evomi with a browser User-Agent, 200 in 1.5 s — so before
climbing, check what User-Agent the source's own request sends, and whether the
headed browser's 403 and the plain client's 200 are still both true today.
Next, in order: Patchright headed
(`labkit[stealth]`, in price-scout's image since its PR #28; the ladder's step for
Cloudflare), then capturing the category page's own data call (`capture=`), then
the same steps from Evomi ES exits (PCComponentes is a Spanish shop). All run with
price-scout's `python -m pricescout.probe_pcc --rung 2,3 --country PT,ES`, which
prints bytes, seconds, the document status and the wall's vendor and headers per
read; its results go to the "PCComponentes climb, Dec 2026" table in price-scout's
docs/agent/sources.md. As of 2026-12-23 none of these has run on the Pi,
so no step has won and no bytes or seconds are recorded for them. If none works,
Camoufox (step 4 of the ladder) is the next thing to add to labkit. When that
climb ends, replace "nothing yet" in the row above with the step that won (or add
what each step returned, with bytes and seconds per read) and update the date.

Being climbed on Idealista (house-hunt, 2026-12-20), one step at a time from the
Pi through Evomi at the current polite pace: a fresh proxy session that loads the
home page before the search, then Patchright with DataDome's own script hosts let
through (`allow_hosts` lets only dd.idealista.pt through today), then capturing
the search page's own data call (`capture=`). Idealista's official API is not a
step: the key applied for on 2026-10-12 never arrived. A step wins only if it
reads all four zones; if none does, Camoufox (step 4 of the ladder) is the next
thing to add to labkit. When that climb ends, replace "nothing yet" in the
Idealista row with the step that won (or add what each step returned, with bytes
and seconds per read) and update the date.

## Adding a site

1. Probe with the cheapest rung, through the proxy, and save the raw page
   (house-hunt's `scripts/probe.py` is a model).
2. Climb one rung at a time. Note bytes and seconds per read.
3. Write the parser from a recorded page (fixture), with a test for each known-bad
   page.
4. Add a row to the table above in the same PR.
