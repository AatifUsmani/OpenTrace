"""Typed configuration for local OpenTrace paths."""

from pathlib import Path
import os
import sys

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    """Return a conventional per-user application data directory."""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "OpenTrace"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "OpenTrace"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "opentrace"


class Settings(BaseSettings):
    """Validated local paths; constructing settings never creates files or directories."""

    model_config = SettingsConfigDict(extra="ignore", validate_assignment=True)

    data_dir: Path = Field(default_factory=default_data_dir, validation_alias="OPENTRACE_DATA_DIR")
    sqlite_db_path: Path | None = Field(default=None, validation_alias="OPENTRACE_DB_PATH")
    relate_store_path: Path | None = Field(default=None, validation_alias="OPENTRACE_RELATE_PATH")

    @model_validator(mode="after")
    def set_default_database_path(self) -> "Settings":
        """Use the configured data directory unless the DB path was explicitly overridden."""
        if self.sqlite_db_path is None:
            self.sqlite_db_path = self.data_dir / "opentrace.sqlite3"
        if self.relate_store_path is None:
            self.relate_store_path = self.data_dir / "opentrace-relate"
        if not self.data_dir.is_absolute():
            raise ValueError("OPENTRACE_DATA_DIR must be an absolute path")
        if not self.sqlite_db_path.is_absolute():
            raise ValueError("OPENTRACE_DB_PATH must be an absolute path")
        if not self.relate_store_path.is_absolute():
            raise ValueError("OPENTRACE_RELATE_PATH must be an absolute path")
        return self
