# Free Piano Hunter

A free weighted 88-key digital piano is sitting on Craigslist right now. You just don't know about it yet.

Free Piano Hunter watches public classifieds for free electric, digital, or electronic 88-key pianos with weighted, hammer, graded hammer, GHA, or progressive hammer action. It scores listings, drops the acoustics and the short keyboards, and sends an alert when something real appears.

It runs on your phone, a server, or a cron job. Your ZIP stays local. The scanner does not bypass captchas or logins. Craigslist is the unattended source. Everything else is optional or fed in by you.

![Free Piano Hunter](assets/piano-hero.jpg)

## What it does

- Craigslist search through the public JSON endpoint with rate limiting and distance filtering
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

MIT © 2026 Michael Ware.
