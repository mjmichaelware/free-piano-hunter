# Security

## Supported versions

The latest `main` branch is supported.

## Reporting a vulnerability

Please open a private GitHub security advisory on this repository, or contact the owner through GitHub. Do not file a public issue for credential leaks or remote-code bugs.

## Secrets

This repository is public. Never commit:

- `config.toml` with a real ZIP, coordinates, tokens, or webhook URLs
- `.env` files
- Google service-account JSON
- SMTP passwords, bot tokens, or GitHub personal access tokens

Use environment variables, GitHub Actions secrets, or a cloud secret manager.

GitHub Actions scan logs are public on this repository. The scheduled workflow redacts ZIP, coordinates, and the ntfy topic, and it stores listing history as encrypted `hunter.db.enc` rather than a public artifact.

## Access policy

Free Piano Hunter is a read-only classifieds monitor. It must not:

- Bypass captchas or bot protection
- Log into KSL or Facebook
- Scrape or reuse session cookies or credentials

If a source blocks plain HTTP, the scanner reports the source as unavailable.

## Dependencies

Runtime dependencies are intentionally small (`beautifulsoup4`, `tzdata`, and `tomli` on Python 3.10). Optional Google extras are installed only when you ask for them.
