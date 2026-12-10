"""Sanity-check project metadata using only the Python standard library."""

import pathlib
import tomllib


PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_project_metadata_has_no_external_service_dependencies() -> None:
    """Runtime dependencies must not require a database or hosted service."""
    with (PROJECT_ROOT / "pyproject.toml").open("rb") as project_file:
        project = tomllib.load(project_file)

    metadata = project["project"]
    assert metadata["name"] == "opentrace-core"
    assert metadata["requires-python"] == ">=3.12"
    assert metadata["dependencies"] == ["pydantic-settings>=2.7,<3", "relate-db==1.6.0"]
    dev_dependencies = project["dependency-groups"]["dev"]
    assert any("pytest" in dependency for dependency in dev_dependencies)
    assert any("ruff" in dependency for dependency in dev_dependencies)
