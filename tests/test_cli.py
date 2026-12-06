from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

from app.cli import _initialize_config, main


def test_init_creates_private_config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    _initialize_config()

    config = tmp_path / ".env"
    assert config.is_file()
    assert "APP_SECRET_KEY=" in config.read_text(encoding="utf-8")
    if __import__("os").name == "posix":
        assert config.stat().st_mode & 0o777 == 0o600


def test_init_refuses_to_overwrite_existing_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".env"
    config.write_text("KEEP_ME=true\n", encoding="utf-8")

    with pytest.raises(SystemExit, match="Refusing to overwrite"):
        _initialize_config()

    assert config.read_text(encoding="utf-8") == "KEEP_ME=true\n"


def test_cli_passes_settings_and_overrides_to_uvicorn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = SimpleNamespace(
        app_host="127.0.0.1",
        app_port=8000,
        app_env="production",
        log_level="DEBUG",
    )
    monkeypatch.setattr("app.config.get_settings", lambda: settings)
    calls: dict[str, object] = {}

    def fake_run(app: str, **kwargs: object) -> None:
        calls["app"] = app
        calls.update(kwargs)

    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=fake_run))

    main(["--host", "0.0.0.0", "--port", "9000", "--reload"])

    assert calls == {
        "app": "app.main:app",
        "host": "0.0.0.0",
        "port": 9000,
        "reload": True,
        "log_level": "debug",
    }
