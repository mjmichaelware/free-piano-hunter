#!/usr/bin/env bash
# Create a virtualenv, install Free Piano Hunter, and write a local config.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [ -n "${PYTHON:-}" ]; then
  :
elif command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  echo "Python 3 is required. On Termux: pkg install python" >&2
  exit 1
fi

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3 is required. On Termux: pkg install python" >&2
  exit 1
fi

"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Python 3.10 or newer is required." >&2
  exit 1
}

"$PYTHON" -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .

mkdir -p data
if [ ! -f config.toml ]; then
  cp config.example.toml config.toml
  echo "Wrote config.toml from config.example.toml"
else
  echo "Keeping existing config.toml"
fi

echo
echo "Edit config.toml and set location.zip (and lat/lon if you know them)."
echo "Then run: .venv/bin/free-piano-hunter scan --craigslist-only"
