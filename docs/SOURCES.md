# Sources

## Craigslist

Craigslist is the supported unattended source. Free Piano Hunter calls the public search JSON:

```text
https://sapi.craigslist.org/web/v8/postings/search/full
```

Requests include your ZIP, radius, and a normal Referer. The client:

- Waits `sources.rate_limit_seconds` (default 1.15) between calls
- Retries Craigslist once on transient errors
- Stops the source after HTTP 429 or repeated 403
- Decodes the compact item arrays
- Filters by haversine distance from your coordinates
- Optionally opens listing pages for the description, photos, and original post time

A default scan searches free (`zip`), musical instruments (`msa`), and for-sale (`sss`) with `max_price=1`, plus an unfiltered nearby free scan that keeps only music-related titles.

Craigslist may change this undocumented JSON format. If decoding fails, the run exits with code 2.

## KSL Classifieds

KSL often returns HTTP 403 to plain clients. The optional probe performs ordinary GETs of the public free piano and keyboard search pages and then reports `unavailable`. It does not solve captchas, rotate identities, or log in.

Search pages (statewide/regional, no radius):

- https://classifieds.ksl.com/v2/search/cat/FREE/keyword/piano
- https://classifieds.ksl.com/v2/search/cat/FREE/keyword/keyboard

Enable with `sources.ksl = true` or `FPH_SOURCE_KSL=true`. Prefer a browser, a JSON export, or alert email if the probe is blocked.

## Facebook Marketplace

Marketplace usually redirects logged-out clients to login. The optional probe reports that state. It does not sign in, reuse cookies, or bypass checkpoints.

Set `location.facebook_marketplace_city` to your Marketplace city slug if you enable `sources.facebook`.

## JSON file

```sh
.venv/bin/free-piano-hunter scan --craigslist-only
# or set sources.json_file = "examples/listings.json" in config.toml, then:
.venv/bin/free-piano-hunter scan
```

Each object needs a `title`. Useful fields: `id`, `source`, `description`, `price`, `url`, `lat`, `lon`, `image_urls`.

## Saved-search alert emails

Forward or save alert messages into a directory and set `sources.email_dir`. The parser reads `.eml`, `.txt`, and `.html` files and extracts Craigslist, KSL listing, and Facebook Marketplace item URLs.

This is the supported way to include KSL or Facebook without logging in from the scanner.
