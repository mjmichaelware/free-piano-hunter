from pathlib import Path

from free_piano_hunter.cli import main


def test_help(capsys):
    try:
        code = main(["--help"])
    except SystemExit as exc:
        code = exc.code
    assert code == 0
    out = capsys.readouterr().out
    assert "free-piano-hunter" in out
    assert "scan" in out


def test_classify_cli(capsys):
    assert main(["classify", "Yamaha P-125 digital piano", "--description", "88 keys weighted free"]) == 0
    out = capsys.readouterr().out
    assert '"status": "match"' in out


def test_init_and_status(tmp_path: Path, monkeypatch, capsys):
    dest = tmp_path / "config.toml"
    assert main(["init", "--path", str(dest)]) == 0
    assert dest.exists()
    monkeypatch.setenv("FPH_CONFIG", str(dest))
    monkeypatch.setenv("FPH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("FPH_ZIP", "12345")
    assert main(["--config", str(dest), "status"]) == 0
    out = capsys.readouterr().out
    assert "sqlite" in out
