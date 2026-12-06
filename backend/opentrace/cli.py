"""Command-line interface for OpenTrace Core."""

import argparse
from collections.abc import Sequence
from pathlib import Path

from opentrace.config import Settings


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser without performing application work."""
    parser = argparse.ArgumentParser(
        prog="opentrace",
        description="Inspect and manage local personal-data imports.",
    )
    parser.add_argument("--version", action="version", version="opentrace 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("inspect", help="show configured local storage paths")

    import_parser = commands.add_parser(
        "import", help="import a supported local export (not implemented)"
    )
    import_parser.add_argument("source", type=Path, help="path to a local export file")

    commands.add_parser("summary", help="show a summary of imported data (not implemented)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run a command; stubs clearly report that import/storage are not implemented."""
    args = build_parser().parse_args(argv)

    if args.command == "inspect":
        settings = Settings()
        print(f"Data directory: {settings.data_dir}")
        print(f"Data directory exists: {settings.data_dir.exists()}")
        print(f"SQLite database: {settings.sqlite_db_path}")
        print(f"Database exists: {settings.sqlite_db_path.exists()}")
        print("No files or directories were created.")
        return 0

    if args.command == "import":
        print("Import is not implemented yet; the source file was not opened.")
        return 2

    if args.command == "summary":
        print("Summary is not implemented yet; no database was opened.")
        return 2

    return 2
