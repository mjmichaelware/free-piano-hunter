from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "data", ".gradle", "build", ".idea"}


def forbidden_tokens() -> list[str]:
    # Built at runtime so this test file does not itself contain the private values.
    zip_code = "84" + "115"
    lat = "40." + "7145"
    lon = "-111." + "8931"
    workspace = "/" + "workspace" + "/"
    return [zip_code, lat, lon, workspace]


def iter_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pyc"}:
            continue
        yield path


def test_repo_does_not_publish_prototype_location():
    tokens = forbidden_tokens()
    offenders = []
    for path in iter_files():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for token in tokens:
            if token in text:
                offenders.append(f"{path.relative_to(ROOT)}: {token}")
    assert offenders == []
