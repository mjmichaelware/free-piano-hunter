# Contributing

Thanks for helping improve Free Piano Hunter.

## Setup

```sh
git clone https://github.com/mjmichaelware/free-piano-hunter.git
cd free-piano-hunter
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## Guidelines

- Keep location data, API keys, and webhook URLs out of commits. Use `config.toml` and environment variables.
- Do not add captcha bypasses, login automation, cookie scraping, or other anti-bot evasion.
- Tests must not hit the network. Use fixtures.
- Match the existing CLI style: JSON on stdout, errors on stderr.
- Update docs when you add a source, alert channel, or config key.

## Pull requests

1. Create a branch from `main`.
2. Add or update tests.
3. Run `pytest`.
4. Open a pull request that explains the change and any privacy impact.

By contributing you agree that your work is licensed under the MIT License.
