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
    assert settings.relate_store_path == data_dir / "opentrace-relate"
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
    assert settings.relate_store_path.is_absolute()
    assert settings.ollama_url == "http://127.0.0.1:11434"
    assert settings.ollama_model == "qwen3.5:9b"
    assert settings.cloud_model == "gpt-4o-mini"


def test_local_ollama_url_and_model_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("OPENTRACE_OLLAMA_URL", "http://127.0.0.1:12000")
    monkeypatch.setenv("OPENTRACE_OLLAMA_MODEL", "qwen3.5:9b-instruct")

    settings = Settings()

    assert settings.ollama_url == "http://127.0.0.1:12000"
    assert settings.ollama_model == "qwen3.5:9b-instruct"


def test_cloud_provider_configuration_can_be_overridden(monkeypatch) -> None:
    monkeypatch.setenv("OPENTRACE_CLOUD_API_KEY", "test-key")
    monkeypatch.setenv("OPENTRACE_CLOUD_MODEL", "compatible-model")
    monkeypatch.setenv("OPENTRACE_CLOUD_BASE_URL", "https://example.test/v1")

    settings = Settings()

    assert settings.cloud_api_key == "test-key"
    assert settings.cloud_model == "compatible-model"
    assert settings.cloud_base_url == "https://example.test/v1"


def test_relate_store_path_can_be_overridden_without_creating_it(
    monkeypatch, tmp_path: Path
) -> None:
    data_dir = tmp_path / "data"
    graph_path = tmp_path / "custom" / "graph"
    monkeypatch.setenv("OPENTRACE_DATA_DIR", str(data_dir))
    monkeypatch.setenv("OPENTRACE_RELATE_PATH", str(graph_path))

    settings = Settings()

    assert settings.relate_store_path == graph_path
    assert not graph_path.parent.exists()


def test_relative_relate_store_path_is_rejected(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("OPENTRACE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OPENTRACE_RELATE_PATH", "relative/graph")

    with pytest.raises(ValidationError, match="must be an absolute path"):
        Settings()
