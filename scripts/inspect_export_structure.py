"""Create a local, value-free structural inventory of JSON export files.

The report deliberately replaces export-root and filename components with
aliases. It records schema shape (keys and JSON value types), never payload
values. The generated report should remain local and untracked.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

DEFAULT_MAX_FILE_BYTES = 128 * 1024 * 1024
REPORT_DIRECTORY = ".opentrace-fixtures"
REPORT_FILENAME = "phase1-structural-inventory.json"

# These directory names describe export categories. Other directory names may
# contain account, conversation, or other identifiers and are replaced.
KNOWN_EXPORT_DIRECTORIES = {
    "ads_information",
    "ads_and_topics",
    "instagram_ads_and_businesses",
    "apps_and_websites_off_of_instagram",
    "apps_and_websites",
    "connections",
    "contacts",
    "followers_and_following",
    "logged_information",
    "link_history",
    "past_instagram_insights",
    "personal_information",
    "autofill_information",
    "device_information",
    "information_about_you",
    "preferences",
    "settings",
    "your_topics",
    "security_and_login_information",
    "login_and_profile_creation",
    "your_instagram_activity",
    "avatars_store",
    "comments",
    "events",
    "instants",
    "likes",
    "media",
    "messages",
    "monetization",
    "other_activity",
    "posts",
    "saved",
    "shopping",
    "story_interactions",
    "threads",
    "photos",
    "videos",
    "audio",
    "other",
}

# Only output keys known to be schema-like. Arbitrary object keys can contain
# user/account identifiers in some export categories, so unknown keys become a
# placeholder instead of being copied into the report.
KNOWN_SCHEMA_KEYS = {
    "timestamp",
    "timestamp_value",
    "media",
    "label_values",
    "label",
    "value",
    "href",
    "vec",
    "dict",
    "title",
    "name",
    "username",
    "url",
    "string_list_data",
    "relationships_following",
    "relationships_followers",
    "media_list_data",
    "saved_saved_media",
    "likes_media_likes",
    "comments_media_comments",
    "profile",
    "media_owner",
    "creation_timestamp",
    "data",
    "attachments",
    "string_map_data",
    "share",
    "uri",
    "title",
    "text",
    "is_active",
    "string_value",
    "media_id",
    "owner",
}


def json_type(value: Any) -> str:
    """Return a JSON-level type label, distinguishing booleans from integers."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "unknown"


def safe_relative_path(
    path: Path, root: Path, export_aliases: dict[str, str], file_index: int
) -> str:
    """Return a category path that excludes account names and original filenames."""
    relative = path.relative_to(root)
    parts = list(relative.parts)
    if not parts:
        return f"file-{file_index:04d}.json"

    first = parts[0]
    if first.startswith("instagram-"):
        parts[0] = export_aliases[first]
    elif len(parts) > 1:
        # A standalone JSON file (for example, a user-selected fixture) has no
        # export root; use a fixed alias rather than exposing its filename.
        parts[0] = "loose-source"

    safe_parts = [parts[0]]
    for component in parts[1:-1]:
        if component in KNOWN_EXPORT_DIRECTORIES:
            safe_parts.append(component)
        else:
            safe_parts.append("redacted-folder")

    safe_parts.append(f"file-{file_index:04d}.json")
    return "/".join(safe_parts)


def sample_field_types(document: Any) -> list[dict[str, Any]]:
    """Summarize field names and types from a few records without values."""
    samples = document[:3] if isinstance(document, list) else [document]
    observed: dict[str, set[str]] = defaultdict(set)

    def collect(value: Any, prefix: str = "", depth: int = 0) -> None:
        if depth >= 3:
            return
        if isinstance(value, dict):
            for key, child in list(value.items())[:80]:
                # Only allow known schema keys. A key can itself contain a
                # person's name or account identifier in some JSON categories.
                field_name = key if key in KNOWN_SCHEMA_KEYS else "<other-key>"
                field_path = f"{prefix}.{field_name}" if prefix else field_name
                observed[field_path].add(json_type(child))
                if isinstance(child, (dict, list)):
                    collect(child, field_path, depth + 1)
        elif isinstance(value, list):
            for child in value[:3]:
                if isinstance(child, (dict, list)):
                    collect(child, prefix, depth + 1)

    for sample in samples:
        collect(sample)

    return [
        {"field": field, "observed_types": sorted(types)}
        for field, types in sorted(observed.items())[:120]
    ]


def inspect_file(
    path: Path, root: Path, max_file_bytes: int, export_aliases: dict[str, str], index: int
) -> dict[str, Any]:
    """Inspect one JSON file, reporting a safe error code rather than exception text."""
    relative_path = safe_relative_path(path, root, export_aliases, index)
    size_bytes = path.stat(follow_symlinks=False).st_size
    result: dict[str, Any] = {"relative_path": relative_path, "size_bytes": size_bytes}

    if size_bytes > max_file_bytes:
        result["status"] = "skipped_size_limit"
        return result

    try:
        with path.open("r", encoding="utf-8-sig") as stream:
            document = json.load(stream, parse_constant=_reject_non_json_constant)
    except UnicodeDecodeError:
        result["status"] = "invalid_encoding"
        return result
    except (json.JSONDecodeError, ValueError, RecursionError):
        result["status"] = "invalid_json"
        return result
    except OSError:
        result["status"] = "unreadable"
        return result

    result["status"] = "inspected"
    result["top_level_type"] = json_type(document)
    if isinstance(document, dict):
        # Keys are structural schema information; actual values are never emitted.
        result["top_level_keys"] = sorted(
            key if key in KNOWN_SCHEMA_KEYS else "<other-key>"
            for key in document
            if isinstance(key, str)
        )[:120]
    else:
        result["top_level_keys"] = []
    if isinstance(document, list):
        result["array_length"] = len(document)
    result["sample_field_types"] = sample_field_types(document)
    return result


def _reject_non_json_constant(value: str) -> None:
    """Reject JavaScript NaN/Infinity spellings that Python otherwise accepts."""
    raise ValueError(f"non-standard JSON constant: {value}")


def build_inventory(root: Path, max_file_bytes: int) -> dict[str, Any]:
    """Inspect JSON files under ``root`` and build an anonymized report."""
    root = root.resolve(strict=True)
    export_roots = sorted(
        child.name
        for child in root.iterdir()
        if child.is_dir() and child.name.startswith("instagram-") and not child.is_symlink()
    )
    export_aliases = {name: f"export-{index:02d}" for index, name in enumerate(export_roots, 1)}

    files: list[dict[str, Any]] = []
    candidates = sorted(
        (
            path
            for path in root.rglob("*")
            if path.suffix.lower() == ".json" and not path.is_symlink()
        ),
        key=lambda item: item.as_posix().casefold(),
    )
    for index, path in enumerate(candidates, 1):
        files.append(inspect_file(path, root, max_file_bytes, export_aliases, index))

    groups: dict[str, Counter[str]] = defaultdict(Counter)
    for item in files:
        group = str(Path(item["relative_path"]).parent)
        groups[group][item["status"]] += 1

    return {
        "report_version": 1,
        "source_root_alias": "selected-local-export-root",
        "max_file_bytes": max_file_bytes,
        "summary": {
            "json_files_found": len(files),
            "files_inspected": sum(item["status"] == "inspected" for item in files),
            "files_skipped_by_size": sum(item["status"] == "skipped_size_limit" for item in files),
            "files_with_errors": sum(
                item["status"] in {"invalid_encoding", "invalid_json", "unreadable"}
                for item in files
            ),
            "category_groups": len(groups),
        },
        "groups": [
            {"relative_category": category, "file_counts_by_status": dict(sorted(counts.items()))}
            for category, counts in sorted(groups.items())
        ],
        "files": files,
    }


def main() -> int:
    """Run the inventory locally and write it beneath the ignored fixture directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="local export root to inspect")
    parser.add_argument(
        "--max-file-mib",
        type=int,
        default=DEFAULT_MAX_FILE_BYTES // (1024 * 1024),
        help="skip larger JSON files instead of loading them into memory",
    )
    parser.add_argument("--output", type=Path, help="optional local report path")
    args = parser.parse_args()

    if args.max_file_mib < 1:
        parser.error("--max-file-mib must be positive")
    if not args.root.is_dir():
        parser.error("root must be an existing directory")

    inventory = build_inventory(args.root, args.max_file_mib * 1024 * 1024)
    output = args.output or Path(REPORT_DIRECTORY) / REPORT_FILENAME
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False) + os.linesep, encoding="utf-8"
    )

    summary = inventory["summary"]
    print(
        "Structural inventory complete: "
        f"{summary['json_files_found']} JSON files found, "
        f"{summary['files_inspected']} inspected, "
        f"{summary['files_skipped_by_size']} skipped by size, "
        f"{summary['files_with_errors']} unreadable/invalid, "
        f"{summary['category_groups']} category groups."
    )
    print("No JSON values were printed. Paths and filenames are anonymized in the local report.")
    print(f"Local report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
