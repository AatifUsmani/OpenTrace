"""Configuration tests use temporary paths and never create user data."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from opentrace.config import Settings


def test_settings_default_database_is_inside_local_data_directory(
    monkeypatch, tmp_path: Path
) -> None:
    data_dir = tmp_path / "private-local-data"
    monkeypatch.setenv("OPENTRACE_DATA_DIR", str(data_dir))
    monkeypatch.delenv("OPENTRACE_DB_PATH", raising=False)

    settings = Settings()

    assert settings.data_dir == data_dir
    assert settings.sqlite_db_path == data_dir / "opentrace.sqlite3"
    assert not data_dir.exists()


def test_database_path_can_be_overridden_without_creating_it(monkeypatch, tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    database_path = tmp_path / "custom" / "trace.sqlite3"
    monkeypatch.setenv("OPENTRACE_DATA_DIR", str(data_dir))
    monkeypatch.setenv("OPENTRACE_DB_PATH", str(database_path))

    settings = Settings()

    assert settings.sqlite_db_path == database_path
    assert not database_path.parent.exists()


def test_relative_data_directory_is_rejected(monkeypatch) -> None:
    monkeypatch.setenv("OPENTRACE_DATA_DIR", "relative/data")
    monkeypatch.delenv("OPENTRACE_DB_PATH", raising=False)

    with pytest.raises(ValidationError, match="must be an absolute path"):
        Settings()


def test_default_settings_have_absolute_paths() -> None:
    settings = Settings(_env_file=None)

    assert settings.data_dir.is_absolute()
    assert settings.sqlite_db_path.is_absolute()
