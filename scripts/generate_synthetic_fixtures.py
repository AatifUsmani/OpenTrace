#!/usr/bin/env python3
"""Generate synthetic-only importer fixtures in an explicit output directory."""

import argparse
from pathlib import Path

from opentrace.synthetic_data import generate_fixtures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="directory for generated files (use an ignored or temporary directory)",
    )
    args = parser.parse_args()

    for fixture_path in generate_fixtures(args.output_dir):
        print(f"Generated {fixture_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
