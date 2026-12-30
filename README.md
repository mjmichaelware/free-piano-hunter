# Free Piano Hunter

A free weighted 88-key digital piano is sitting on Craigslist right now. You just don't know about it yet.

Free Piano Hunter watches public classifieds for free electric, digital, or electronic 88-key pianos with weighted, hammer, graded hammer, GHA, or progressive hammer action. It scores listings, drops the acoustics and the short keyboards, and sends an alert when something real appears.

It runs on your phone, a server, or a cron job. Your ZIP stays local. The scanner does not bypass captchas or logins. Craigslist is the unattended source. Everything else is optional or fed in by you.

![Free Piano Hunter](assets/piano-hero.jpg)

## What it does

- Craigslist search through the public JSON endpoint with rate limiting and distance filtering
- Optional OfferUp, Trash Nothing, and Nextdoor scans, configured by city or group slug
- Native Android app that scans on the phone and sends a notification for each new match
- Classifier + model lookup table (Yamaha, Casio, Roland, Kawai, Korg, Alesis, Donner)
- Optional LLM classifier (OpenAI-compatible, Gemini, xAI, or local Ollama)
- Alerts via ntfy.sh, Pushover, Telegram, Discord, Slack, webhook, SMTP, or Termux
- SQLite history, optional Sheets/Drive export, optional GitHub issue
- MCP server with scan, list, mark, and status tools

## Quick start

```bash
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
./install.sh
nano config.toml   # set location.zip
.venv/bin/free-piano-hunter scan --craigslist-only
```

Default cadence is every 30 minutes from 08:00–21:00 local, plus overnight checks. Config, credentials, and data stay gitignored.

Optional Python sources: set `sources.offerup`, `sources.trashnothing`, or `sources.nextdoor` and the matching city or group slug in `config.toml`. Details: [docs/SOURCES.md](docs/SOURCES.md).

## Android app

A native app lives in [`android/`](android/). After this change is merged, GitHub Actions builds an APK and attaches it to a GitHub Release. Download that APK on your phone. Pull requests also upload the APK as a workflow artifact.

1. On the phone, open the release APK and allow installs from the browser or Files app if Android asks.
2. Open Free Piano Hunter and enter your ZIP, radius, and city slug in Settings. The city slug is used for OfferUp, Trash Nothing, and Nextdoor. Add a source-specific slug if a site uses a different one.
3. Allow notifications when the app asks, or use **Allow notifications** in Settings.
4. Set battery use to unrestricted so background scans can run: Settings → Apps → Free Piano Hunter → Battery → Unrestricted. The in-app **Unrestricted battery use** button opens the system prompt.
5. Tap **Scan now** to run immediately. WorkManager also scans about every 15 minutes from 08:00 to 21:00 local time, plus checks around midnight, 3:00, and 6:00.
6. Use **Test notification** to confirm alerts. Each new match or possible match notifies once, with title, price, location, action, age, and a photo when the listing has one. Tapping the notification opens the listing.

The dashboard shows each source as ok or failed, with the reason, how many listings were checked, and the last scan time. History lists previous scans. Listings are grouped into matches, possible matches, and rejected ads. KSL Classifieds and Facebook Marketplace open in the browser because those sites cannot be scanned directly.

The app reads the same public pages as the Python scanner. It does not bypass captchas, evade bot checks, or scrape credentials.

To keep release APKs signed the same way across updates, add these GitHub Actions secrets (do not commit the keystore):

- `ANDROID_KEYSTORE_BASE64` — base64 of the release `.jks`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

If those secrets are missing, CI still builds an installable APK signed with the debug key.

MIT © 2026 Michael Ware.
