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

## Per site

| Site | Wall | What works | Learned |
|---|---|---|---|
| KuantoKusta | Akamai | headed Chromium on Xvfb; httpx and headless are refused | 2026-10-07 |
| Idealista | Cloudflare "Just a moment" to httpx and Playwright since 2026-10; since 2026-12-18 19:15 every search is refused to Patchright too ("blocked", wall vendor not identified: Cloudflare, or DataDome, whose tag the page loads from dd.idealista.pt) | **nothing yet.** Patchright headed Chromium on Xvfb through Evomi PT exits (`allow_hosts` www.idealista.pt, dd.idealista.pt, challenges.cloudflare.com; about 105 KB a page), a blocked zone retried on a new session after 20 s then 60 s (house-hunt `run.BROWSER_RETRY_PAUSE_S`) plus catch-up runs, read all four zones from 2026-10-11 to 2026-12-18; since then 10 passes in a row (2 catch-up runs among them) lose all 4 searches; the bytes of a refused read were not recorded | 2026-12-20 |
| TAP (booking engine) | Angular app | Patchright + `capture="bfm/rest/booking/availability/search"` on the `booking.flytap.com/booking/flights/deeplink` URL, about 5 MB a read | 2026-10-15 |
| easyJet | Akamai, pages and data API | **nothing yet.** httpx 403; Patchright 403 even after a homepage warm-up; Evomi Scraper API (browser mode) ends in Access Denied; Camoufox reaches "Pick Flights", but `POST /funnel/api/query` (the fares) gets 403; Shard Browser (closed-source Chromium) is refused at the deeplink | 2026-10-16 |
| AliExpress | browser-rendered product pages | search data in `_init_data_` JSON; product pages skipped | 2026-10-07 |
| OLX Portugal | refuses plain clients | headed browser fetching only the served document (price-scout `OlxBrowser`); the data is `window.__PRERENDERED_STATE__` | 2026-10 |
| PCComponentes (pccomponentes.pt) | 403 from Cloudflare: httpx and its search (`/buscar/?query=`) refused since 2026-10-21; since 2026-12-18 15:15 the category pages in the headed browser too; by 2026-12-23 the wall is identified as Cloudflare (labkit `block_vendor` on the refused page; labwatch "blocked 403 (cloudflare)", 4 runs in a row) | **nothing yet.** Headed Chromium on Xvfb through Evomi read the category pages (data in `window.__staticRouterHydrationData`) with one retry on a new session after the usual first-page 403 (price-scout `run.RETRY_BLOCKED`) from 2026-10-21 to 2026-12-18. The climb so far, from the Pi through Evomi PT exits: a new proxy session on each retry plus a warm-up on the home page (price-scout `run.WARM_UP`, `BrowserFetcher.renew`) is still refused, 403 on every pass since 2026-12-20 08:15 (20 passes by 2026-12-21; labwatch has shown "Price source down: PCComponentes" since 2026-12-22 10:15, 25 passes). Patchright (in price-scout's image since its PR #28), the category page's own data call and Evomi ES exits have not run on the Pi yet: `pricescout.probe_pcc --rung 2,3 --country PT,ES` is next, and its results go to the "PCComponentes climb, Dec 2026" table in price-scout's docs/agent/sources.md; the bytes and seconds of a refused read were not recorded | 2026-12-23 |

Still untried on easyJet: a longer warm-up on one session, other exit countries,
and a logged-in session. Shard Browser (ShardX, Linux x64 only) needs `unzip` and
`--no-sandbox` in a container and takes SOCKS5 proxies (Evomi port 1002).

Being climbed on PCComponentes (price-scout, 2026-12-19, updated 2026-12-23), one
step at a time from the Pi through Evomi at a polite pace. The wall is Cloudflare:
by 2026-12-23 the refused pages carry its marks (labkit `block_vendor`, 4 runs in
a row). Done: a new proxy session on each retry plus a warm-up on the home page;
still 403 (see the row above). Next, in order: Patchright headed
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
