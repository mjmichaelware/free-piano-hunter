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

## OfferUp

OfferUp is optional and off by default. Enable `sources.offerup` and set `location.offerup_city` or `location.city_slug` to your OfferUp city slug, for example `your-city-st`.

The scanner reads public category pages:

```text
https://offerup.com/c/musical-instruments/music-keyboard/in/YOUR_CITY_SLUG
https://offerup.com/c/musical-instruments/in/YOUR_CITY_SLUG
https://offerup.com/t/free/in/YOUR_CITY_SLUG
```

Listing JSON is taken from the public `__NEXT_DATA__` payload. Individual item pages often return HTTP 403 to plain clients, so those pages are not opened. Locations are city names; exact distance is usually unknown.

## Trash Nothing

Trash Nothing is optional and off by default. Enable `sources.trashnothing` and set `location.trashnothing_group` or `location.city_slug` to the public group slug, for example `your-city-freecycle`.

```text
https://trashnothing.com/YOUR_GROUP_SLUG/browse
https://trashnothing.com/YOUR_GROUP_SLUG/browse?search=piano
```

Only offer posts are kept. When a public post includes coordinates, distance is computed from your configured center.

## Nextdoor

Nextdoor is optional and off by default. Enable `sources.nextdoor` and set `location.nextdoor_city` or `location.city_slug` to your Marketplace city slug, for example `your-city--st`.

```text
https://nextdoor.com/marketplace/YOUR_CITY_SLUG/free/musical-instruments/
https://nextdoor.com/marketplace/YOUR_CITY_SLUG/free/
```

Logged-out pages show a limited public selection, with city-level locations and usually no dates. If Nextdoor redirects to login, the source is reported as unavailable. The scanner does not sign in.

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
