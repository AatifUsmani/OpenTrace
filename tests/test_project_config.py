"""Sanity-check project metadata using only the Python standard library."""

import pathlib
import tomllib


PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_project_metadata_targets_supported_python_without_runtime_dependencies() -> None:
    """The initial foundation should install without application/runtime services."""
    with (PROJECT_ROOT / "pyproject.toml").open("rb") as project_file:
        project = tomllib.load(project_file)

    metadata = project["project"]
    assert metadata["name"] == "opentrace-core"
    assert metadata["requires-python"] == ">=3.12"
    assert metadata["dependencies"] == []
    dev_dependencies = project["dependency-groups"]["dev"]
    assert any("pytest" in dependency for dependency in dev_dependencies)
    assert any("ruff" in dependency for dependency in dev_dependencies)
