#!/usr/bin/env python3
# ruff: noqa: E501
"""Generate and compare cross-platform synthetic personal-data analyses.

Analysis functions only receive public export-shaped records. Hidden truth is opened only
inside evaluation after all three methods have produced their findings.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "artifacts"
SEED = 20261203
SIZES = {"small": 50, "medium": 300, "large": 1800}
PLATFORMS = ("instagram", "youtube", "reddit", "amazon")

# Human-authored alias taxonomy, fixed before generation. This is a transparent semantic
# lexicon baseline, not an embedding model and not derived from the hidden truth file.
CONCEPTS: dict[str, tuple[str, ...]] = {
    "home_gardening": (
        "gardening",
        "horticulture",
        "houseplants",
        "plant care",
        "seed starting",
        "composting",
        "balcony plants",
    ),
    "film_photography": (
        "film photography",
        "analog camera",
        "35mm film",
        "darkroom",
        "photographic film",
        "camera lens",
    ),
    "specialty_coffee": (
        "specialty coffee",
        "espresso",
        "pour over",
        "coffee beans",
        "coffee grinder",
        "barista",
    ),
    "urban_cycling": (
        "urban cycling",
        "bike commuting",
        "bicycle commute",
        "cycling lanes",
        "city biking",
        "bike repair",
    ),
    "tabletop_games": (
        "tabletop games",
        "board games",
        "role playing game",
        "rpg campaign",
        "miniature painting",
        "game night",
    ),
    "budget_travel": (
        "budget travel",
        "train journey",
        "hostel",
        "rail pass",
        "low cost flights",
        "backpacking",
    ),
    "baking": (
        "sourdough",
        "bread baking",
        "fermentation",
        "starter culture",
        "home bakery",
        "bread recipe",
    ),
    "audio_learning": (
        "language learning",
        "spaced repetition",
        "flash cards",
        "pronunciation practice",
        "language exchange",
        "vocabulary study",
    ),
}

# These templates make export-like records while deliberately retaining uneven quality,
# evidence classes, dates, duplicates, sparse signals, off-topic activity, and ambiguous text.
LEXICON: dict[str, dict[str, tuple[str, ...]]] = {
    "instagram": {
        "home_gardening": (
            "Balcony herb garden progress",
            "Indoor plant care tips",
            "Growing tomatoes in a small space",
        ),
        "film_photography": (
            "35mm street photography walk",
            "Trying an old film camera",
            "Developing a roll in the darkroom",
        ),
        "specialty_coffee": (
            "Dialing in an espresso shot",
            "A quiet pour-over morning",
            "Coffee beans from a local roaster",
        ),
        "urban_cycling": (
            "Bike route through downtown",
            "Commuting by bicycle this week",
            "Small repairs before the ride",
        ),
        "tabletop_games": (
            "Our weekend tabletop campaign",
            "Painting miniatures at the table",
            "A new board game night",
        ),
        "budget_travel": (
            "Planning a low-cost train trip",
            "Hostel notes from the coast",
            "Backpacking with one small bag",
        ),
        "baking": (
            "Sourdough starter day twelve",
            "Fresh bread from the home oven",
            "Learning a slower fermentation",
        ),
        "audio_learning": (
            "Practicing new words on the train",
            "Daily language exchange notes",
            "A tiny vocabulary study routine",
        ),
    },
    "youtube": {
        "home_gardening": (
            "How to grow herbs indoors",
            "Horticulture basics for beginners",
            "Houseplant care through winter",
        ),
        "film_photography": (
            "Analog camera review and sample roll",
            "35mm film scanning guide",
            "How a darkroom print is made",
        ),
        "specialty_coffee": (
            "Espresso grinder comparison",
            "Pour over technique explained",
            "How coffee is roasted",
        ),
        "urban_cycling": (
            "City bicycle commute setup",
            "Cycling lane safety discussion",
            "Fixing a commuter bike",
        ),
        "tabletop_games": (
            "Role playing game campaign recap",
            "Board game design review",
            "Painting tabletop miniatures",
        ),
        "budget_travel": (
            "Cheap rail travel across Europe",
            "A practical hostel guide",
            "Backpacking route on a budget",
        ),
        "baking": (
            "Sourdough fermentation explained",
            "Bread baking for beginners",
            "Maintaining a starter culture",
        ),
        "audio_learning": (
            "Spaced repetition language routine",
            "Pronunciation practice lesson",
            "Flash cards that actually help",
        ),
    },
    "reddit": {
        "home_gardening": (
            "What survives on a shady balcony?",
            "Houseplant soil and watering advice",
            "Seed starting questions",
        ),
        "film_photography": (
            "Which 35mm film stock do you like?",
            "Analog camera repair thread",
            "Sharing darkroom prints",
        ),
        "specialty_coffee": (
            "Espresso dialing-in troubleshooting",
            "Pour-over recipes and grinders",
            "Favorite independent coffee roasters",
        ),
        "urban_cycling": (
            "Best bike commute route downtown?",
            "City cycling infrastructure discussion",
            "Bicycle repair stand recommendations",
        ),
        "tabletop_games": (
            "Looking for a role playing group",
            "Tabletop campaign ideas",
            "Board game recommendations",
        ),
        "budget_travel": (
            "Train travel on a tight budget",
            "Hostel etiquette questions",
            "Backpacking packing list",
        ),
        "baking": (
            "Sourdough starter troubleshooting",
            "Bread baking recipe discussion",
            "Fermentation timing questions",
        ),
        "audio_learning": (
            "Language exchange partners wanted",
            "Spaced repetition app discussion",
            "Pronunciation practice tips",
        ),
    },
    "amazon": {
        "home_gardening": (
            "Compact indoor herb planter",
            "Houseplant moisture meter",
            "Seed starting tray set",
        ),
        "film_photography": ("35mm camera strap", "Analog film storage sleeves", "Darkroom timer"),
        "specialty_coffee": ("Hand coffee grinder", "Espresso scale", "Pour-over kettle"),
        "urban_cycling": (
            "City bike lights",
            "Commuter bicycle repair kit",
            "Reflective cycling jacket",
        ),
        "tabletop_games": (
            "Board game organizer",
            "Miniature painting brushes",
            "Role playing dice set",
        ),
        "budget_travel": (
            "Lightweight hostel travel lock",
            "Rail journey packing cubes",
            "Budget backpack rain cover",
        ),
        "baking": ("Sourdough proofing basket", "Bread baking lame", "Fermentation jar"),
        "audio_learning": (
            "Language vocabulary cards",
            "Pronunciation practice headset",
            "Study timer",
        ),
    },
}

TRUTH_PROFILES = {
    "home_gardening": {
        "pattern": "steady",
        "utility": 2,
        "description": "A sustained, cross-platform interest with regular activity throughout the year.",
    },
    "film_photography": {
        "pattern": "fading",
        "utility": 1,
        "description": "Photography interest is concentrated early in the year and then fades.",
    },
    "specialty_coffee": {
        "pattern": "steady",
        "utility": 1,
        "description": "A moderate, recurring coffee-related activity across services.",
    },
    "urban_cycling": {
        "pattern": "growing",
        "utility": 2,
        "description": "Cycling activity grows in the second half of the year across services.",
    },
    "tabletop_games": {
        "pattern": "sparse",
        "utility": 1,
        "description": "A real but sparse game-related signal appears on more than one service.",
    },
    "budget_travel": {
        "pattern": "ambiguous",
        "utility": 0,
        "description": "Travel words appear, but much of the apparent signal is ambiguous or unrelated.",
    },
    "baking": {
        "pattern": "steady",
        "utility": 1,
        "description": "Bread and fermentation activity recur with moderate strength.",
    },
    "audio_learning": {
        "pattern": "weak",
        "utility": 1,
        "description": "Language-learning activity is real but weak and uneven.",
    },
}

NOISE = [
    "Weekend weather looked surprisingly good",
    "Desk lamp arrived and works fine",
    "A note about changing the router",
    "Museum ticket confirmation",
    "Playlist for a rainy afternoon",
    "Replacing an old phone cable",
    "Book club moved to Thursday",
    "Trying a different lunch place",
    "The parcel was delayed again",
    "A documentary about ocean currents",
    "Local news and neighborhood updates",
    "Gift idea for a colleague",
    "A second-hand chair listing",
    "Cloud shapes over the park",
    "Calendar reminder: annual checkup",
    "Sketching a small house by the water",
    "A general guide to saving money",
    "Travel mug review",
]
AMBIGUOUS = [
    "A plant tour at the train station",
    "Camera-ready coffee table styling",
    "Budget planner for a garden project",
    "A game about cycling through the city",
    "Language exchange in a hostel lobby",
    "Film night at the community center",
    "Travel mug for the daily commute",
    "Coffee table book about urban design",
]
STOPWORDS = {
    "about",
    "after",
    "again",
    "along",
    "also",
    "among",
    "and",
    "around",
    "because",
    "before",
    "being",
    "between",
    "could",
    "from",
    "have",
    "into",
    "just",
    "more",
    "most",
    "near",
    "only",
    "other",
    "over",
    "same",
    "some",
    "than",
    "that",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "under",
    "until",
    "very",
    "what",
    "when",
    "where",
    "which",
    "while",
    "with",
    "would",
}


def timestamp_for(rng: random.Random, theme: str | None) -> str:
    # Trend-shaped rates are represented by deterministic month weights.
    if theme == "film_photography":
        month = rng.choices(range(1, 13), weights=[5, 5, 4, 3, 2, 1, 1, 1, 1, 1, 1, 1])[0]
    elif theme == "urban_cycling":
        month = rng.choices(range(1, 13), weights=[1, 1, 1, 2, 2, 3, 4, 5, 5, 6, 6, 6])[0]
    else:
        month = rng.randint(1, 12)
    day = rng.randint(1, 27)
    hour = rng.randint(6, 23)
    return datetime(2025, month, day, hour, rng.randint(0, 59), tzinfo=UTC).isoformat()


def generate(output_dir: Path, count: int, seed: int = SEED) -> None:
    rng = random.Random(seed + count)
    output_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    labels: dict[str, str | None] = {}
    id_counter = 0
    # Signal proportions vary by theme: 2-12%, plus substantial noise and ambiguous entries.
    weights = {
        "home_gardening": 0.12,
        "film_photography": 0.08,
        "specialty_coffee": 0.09,
        "urban_cycling": 0.09,
        "tabletop_games": 0.025,
        "budget_travel": 0.07,
        "baking": 0.08,
        "audio_learning": 0.035,
    }
    theme_names = list(weights)
    for _ in range(count):
        r = rng.random()
        theme = (
            rng.choices(theme_names, weights=[weights[t] for t in theme_names])[0]
            if r < 0.38
            else None
        )
        is_ambiguous = theme is None and r < 0.58
        platform = rng.choice(PLATFORMS)
        id_counter += 1
        if theme is not None:
            title = rng.choice(LEXICON[platform][theme])
            if rng.random() < 0.08:
                title += " — " + rng.choice(NOISE)
            event_type = {
                "instagram": "saved_item",
                "youtube": "watch_history",
                "reddit": "post_or_comment",
                "amazon": "purchase_or_view",
            }[platform]
            evidence_class = {
                "instagram": "observed_saved_activity",
                "youtube": "observed_watch_activity",
                "reddit": "observed_public_activity",
                "amazon": rng.choice(["observed_purchase", "observed_product_view"]),
            }[platform]
        else:
            title = rng.choice(AMBIGUOUS if is_ambiguous else NOISE)
            event_type = {
                "instagram": "saved_item",
                "youtube": "watch_history",
                "reddit": "post_or_comment",
                "amazon": "purchase_or_view",
            }[platform]
            evidence_class = {
                "instagram": "observed_saved_activity",
                "youtube": "observed_watch_activity",
                "reddit": "observed_public_activity",
                "amazon": "observed_product_view",
            }[platform]
        # Short/noisy records are less informative, and Amazon includes both views and purchases.
        if rng.random() < 0.07:
            title = rng.choice(["Untitled", "Recommended item", "Shared link", "Video", ""])
        rec_id = f"syn-{id_counter:05d}"
        records.append(
            {
                "record_id": rec_id,
                "platform": platform,
                "record_type": event_type,
                "timestamp": timestamp_for(rng, theme),
                "title": title,
                "evidence_type": evidence_class,
                "synthetic": True,
                "source_file": {
                    "instagram": "saved_posts.json",
                    "youtube": "watch-history.json",
                    "reddit": "activity.json",
                    "amazon": "order-history.json",
                }[platform],
                "source_locator": f"{platform}:event:{id_counter:05d}",
            }
        )
        # Truth stays in this sidecar map and is never embedded in public records.
        labels[rec_id] = theme
    # A controlled share of duplicate/no-op records tests overcounting and ingestion noise.
    duplicate_n = max(1, count // 100)
    for _ in range(duplicate_n):
        source = rng.choice(records)
        duplicate = dict(source)
        id_counter += 1
        duplicate["record_id"] = f"syn-{id_counter:05d}"
        duplicate["source_locator"] = f"duplicate:event:{id_counter:05d}"
        records.append(duplicate)
        labels[duplicate["record_id"]] = labels.get(source["record_id"])

    truth = {
        "experiment": "Cross-platform synthetic discovery benchmark",
        "synthetic_only": True,
        "seed": seed + count,
        "construction_notes": [
            "No personal export or account data was read.",
            "Latent theme labels and trend profiles exist only in this separate truth file.",
            "Some displayed text is deliberately ambiguous, noisy, short, or duplicated.",
            "Observed activity, purchases, and product views are distinct evidence types.",
        ],
        "profiles": TRUTH_PROFILES,
        "record_labels": labels,
    }
    truth_path = output_dir / "ground_truth.json"
    truth_path.write_text(json.dumps(truth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for platform in PLATFORMS:
        payload = {
            "synthetic": True,
            "platform": platform,
            "records": [r for r in records if r["platform"] == platform],
        }
        (output_dir / f"{platform}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    manifest = {
        "synthetic_only": True,
        "seed": seed + count,
        "record_count": len(records),
        "requested_records": count,
        "platforms": list(PLATFORMS),
        "public_files": [f"{p}.json" for p in PLATFORMS],
        "held_out_file": "ground_truth.json",
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def derive_dataset(source_dir: Path, target_dir: Path, count: int, seed: int) -> None:
    """Create a stratified, reproducible subset and matching isolated truth sidecar."""
    source_records = load_public(source_dir)
    base_records = [r for r in source_records if not r["source_locator"].startswith("duplicate:")]
    source_truth = json.loads((source_dir / "ground_truth.json").read_text(encoding="utf-8"))
    by_platform: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in base_records:
        by_platform[record["platform"]].append(record)

    quotas = {
        platform: count * len(items) / len(base_records) for platform, items in by_platform.items()
    }
    selected_counts = {platform: int(quota) for platform, quota in quotas.items()}
    remainder = count - sum(selected_counts.values())
    for platform in sorted(quotas, key=lambda p: quotas[p] - selected_counts[p], reverse=True)[
        :remainder
    ]:
        selected_counts[platform] += 1
    rng = random.Random(seed)
    selected = []
    for platform, items in by_platform.items():
        selected.extend(rng.sample(items, selected_counts[platform]))
    selected.sort(key=lambda r: (r["timestamp"], r["record_id"]))
    labels = {r["record_id"]: source_truth["record_labels"].get(r["record_id"]) for r in selected}

    duplicate_n = max(1, count // 100)
    for index in range(duplicate_n):
        source = rng.choice(selected)
        duplicate = dict(source)
        duplicate_id = f"sub-{count:04d}-{index + 1:03d}"
        duplicate["record_id"] = duplicate_id
        duplicate["source_locator"] = f"duplicate:event:{duplicate_id}"
        selected.append(duplicate)
        labels[duplicate_id] = labels.get(source["record_id"])

    target_dir.mkdir(parents=True, exist_ok=True)
    truth = {
        "experiment": "Cross-platform synthetic discovery benchmark",
        "synthetic_only": True,
        "seed": seed,
        "construction_notes": [
            "No personal export or account data was read.",
            "Latent theme labels and trend profiles exist only in this separate truth file.",
            "This size is a platform-stratified subset of the shared large synthetic population.",
            "Some displayed text is deliberately ambiguous, noisy, short, or duplicated.",
        ],
        "profiles": TRUTH_PROFILES,
        "record_labels": labels,
    }
    (target_dir / "ground_truth.json").write_text(
        json.dumps(truth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for platform in PLATFORMS:
        payload = {
            "synthetic": True,
            "platform": platform,
            "records": [r for r in selected if r["platform"] == platform],
        }
        (target_dir / f"{platform}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    manifest = {
        "synthetic_only": True,
        "seed": seed,
        "record_count": len(selected),
        "requested_base_records": count,
        "platforms": list(PLATFORMS),
        "public_files": [f"{platform}.json" for platform in PLATFORMS],
        "held_out_file": "ground_truth.json",
        "sampled_from": str(source_dir.name),
        "sampling": "stratified by platform without replacement; duplicate probes regenerated",
    }
    (target_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def prepare_datasets(dataset_root: Path) -> None:
    """Generate one population and nested 300/50 subsets for controlled size comparison."""
    large_dir = dataset_root / "large"
    medium_dir = dataset_root / "medium"
    small_dir = dataset_root / "small"
    generate(large_dir, SIZES["large"], seed=SEED)
    derive_dataset(large_dir, medium_dir, SIZES["medium"], seed=SEED + SIZES["medium"])
    derive_dataset(medium_dir, small_dir, SIZES["small"], seed=SEED + SIZES["small"])


def load_public(dataset_dir: Path, limit: int | None = None) -> list[dict[str, Any]]:
    records = []
    for platform in PLATFORMS:
        payload = json.loads((dataset_dir / f"{platform}.json").read_text(encoding="utf-8"))
        if payload.get("synthetic") is not True:
            raise ValueError(f"Refusing non-synthetic input: {platform}")
        records.extend(payload["records"])
    records.sort(key=lambda r: (r["timestamp"], r["record_id"]))
    if limit is not None:
        records = records[:limit]
    return records


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold()))


def deterministic(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Exact shared-token co-occurrence; intentionally simple conventional baseline."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        for token in tokenize(r["title"]):
            if len(token) >= 5 and token not in STOPWORDS:
                grouped[token].append(r)
    findings = []
    for token, hits in grouped.items():
        platforms = sorted({r["platform"] for r in hits})
        if len(platforms) < 2 or len(hits) < 3:
            continue
        dates = [datetime.fromisoformat(r["timestamp"]) for r in hits]
        monthly = Counter(d.month for d in dates)
        findings.append(
            {
                "finding_id": f"det-{token}",
                "method": "deterministic_exact_token",
                "claim": f"The exact term '{token}' appears in records from {', '.join(platforms)}.",
                "topic": token,
                "evidence_ids": [r["record_id"] for r in hits[:12]],
                "platforms": platforms,
                "record_count": len(hits),
                "date_range": [min(dates).date().isoformat(), max(dates).date().isoformat()],
                "monthly_counts": {str(m): monthly[m] for m in range(1, 13)},
                "confidence": min(0.95, 0.45 + 0.08 * len(platforms) + 0.025 * min(len(hits), 10)),
                "evidence_type": "observed activity / platform export record",
                "limitation": "Text co-occurrence is not proof of causation or targeting.",
            }
        )
    return sorted(findings, key=lambda x: (x["record_count"], x["confidence"]), reverse=True)[:30]


def semantic(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Curated alias-lexicon grouping; transparent semantic baseline, not learned embeddings."""
    findings = []
    for concept, aliases in CONCEPTS.items():
        alias_patterns = [
            re.compile(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", re.I) for alias in aliases
        ]
        hits = [r for r in records if any(p.search(r["title"]) for p in alias_patterns)]
        platforms = sorted({r["platform"] for r in hits})
        if len(platforms) < 2 or len(hits) < 3:
            continue
        dates = [datetime.fromisoformat(r["timestamp"]) for r in hits]
        monthly = Counter(d.month for d in dates)
        findings.append(
            {
                "finding_id": f"sem-{concept}",
                "method": "semantic_curated_alias_lexicon",
                "claim": f"Related wording suggests activity around {concept.replace('_', ' ')} across {', '.join(platforms)}.",
                "topic": concept,
                "matched_aliases": sorted(
                    {
                        a
                        for a, p in zip(aliases, alias_patterns)
                        if any(p.search(r["title"]) for r in records)
                    }
                ),
                "evidence_ids": [r["record_id"] for r in hits[:20]],
                "platforms": platforms,
                "record_count": len(hits),
                "date_range": [min(dates).date().isoformat(), max(dates).date().isoformat()],
                "monthly_counts": {str(m): monthly[m] for m in range(1, 13)},
                "confidence": min(0.95, 0.5 + 0.08 * len(platforms) + 0.02 * min(len(hits), 10)),
                "evidence_type": "observed activity / platform export record",
                "limitation": "Curated aliases may miss expressions or collapse unrelated uses; not an embedding model.",
            }
        )
    return sorted(findings, key=lambda x: (x["record_count"], x["confidence"]), reverse=True)


def retrieval_summaries(records: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    """Bounded retrieval: exact-token candidates and short examples, independent of semantic labels."""
    candidates = deterministic(records)[:limit]
    by_id = {r["record_id"]: r for r in records}
    summaries = []
    for f in candidates:
        examples = [by_id[i] for i in f["evidence_ids"][:3] if i in by_id]
        summaries.append(
            {
                "claim_candidate": f["claim"],
                "topic_label": f["topic"],
                "platforms": f["platforms"],
                "record_count": f["record_count"],
                "date_range": f["date_range"],
                "monthly_counts": f["monthly_counts"],
                "examples": [
                    {
                        "record_id": r["record_id"],
                        "platform": r["platform"],
                        "date": r["timestamp"][:10],
                        "title": r["title"],
                        "evidence_type": r["evidence_type"],
                    }
                    for r in examples
                ],
            }
        )
    return summaries


def llm_assisted(
    records: list[dict[str, Any]], model: str, timeout: float, question: str
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    evidence = retrieval_summaries(records)
    system = (
        "You are auditing a SYNTHETIC-only personal-data experiment. Use only supplied candidates and examples. "
        "Do not infer sensitive traits, causation, ad targeting, or facts about a real person. "
        "Return compact JSON only with {findings:[{question_type, claim, topic, evidence_ids, confidence, evidence_type, caveat}]}. "
        "Return at most one finding for each question type (at most 3 total). Cite only supplied record IDs. "
        "If evidence is weak or ambiguous, omit the finding. Do not combine unrelated generic-word matches into an interest. "
        "Trend claims must follow the supplied monthly counts. Distinguish observed activity, purchase, and product-view evidence. "
        "Confidence is 0..1."
    )
    user = (
        f"Question: {question} Avoid treating counts as causality. Summarized retrieved candidates (maximum 12; "
        "maximum 3 example records each):\n" + json.dumps(evidence, ensure_ascii=False)
    )
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "think": False,
            "format": "json",
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 500},
        }
    ).encode()
    started = time.perf_counter()
    req = Request(
        "http://127.0.0.1:11434/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            decoded = json.loads(response.read())
    except (TimeoutError, URLError, OSError, json.JSONDecodeError) as error:
        elapsed = round((time.perf_counter() - started) * 1000, 1)
        return [], {
            "question": question,
            "model": model,
            "endpoint": "http://127.0.0.1:11434/api/chat",
            "temperature": 0,
            "context_tokens": 4096,
            "max_output_tokens": 500,
            "thinking": False,
            "retrieval_candidate_count": len(evidence),
            "examples_per_candidate_max": 3,
            "wall_ms": elapsed,
            "error": type(error).__name__,
            "error_message": str(error)[:250],
        }
    elapsed = round((time.perf_counter() - started) * 1000, 1)
    content = decoded.get("message", {}).get("content", "{}")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as error:
        return [], {
            "question": question,
            "model": model,
            "endpoint": "http://127.0.0.1:11434/api/chat",
            "temperature": 0,
            "context_tokens": 4096,
            "max_output_tokens": 500,
            "thinking": False,
            "retrieval_candidate_count": len(evidence),
            "examples_per_candidate_max": 3,
            "prompt_characters": len(system) + len(user),
            "wall_ms": elapsed,
            "prompt_tokens": decoded.get("prompt_eval_count"),
            "generated_tokens": decoded.get("eval_count"),
            "error": "JSONDecodeError",
            "error_message": str(error)[:250],
            "response_preview": content[:1200],
        }
    by_id = {r["record_id"]: r for r in records}
    findings = []
    for i, item in enumerate(parsed.get("findings", [])[:3]):
        ids = item.get("evidence_ids", [])
        if not isinstance(ids, list):
            ids = []
        valid_ids = [rid for rid in ids if rid in by_id]
        chosen = [by_id[rid] for rid in valid_ids]
        platforms = sorted({r["platform"] for r in chosen})
        dates = sorted(r["timestamp"][:10] for r in chosen)
        findings.append(
            {
                "finding_id": f"llm-{i + 1}",
                "method": "ollama_retrieval_synthesis",
                "question": question,
                "question_type": item.get("question_type"),
                "claim": str(item.get("claim", ""))[:700],
                "topic": str(item.get("topic", ""))[:100],
                "evidence_ids": valid_ids,
                "invalid_evidence_ids": [x for x in ids if x not in by_id],
                "platforms": platforms,
                "record_count": len(valid_ids),
                "date_range": [dates[0], dates[-1]] if dates else None,
                "confidence": clamp_confidence(item.get("confidence")),
                "evidence_type": str(item.get("evidence_type", "unspecified"))[:100],
                "limitation": str(item.get("caveat", ""))[:400],
            }
        )
    meta = {
        "question": question,
        "model": model,
        "endpoint": "http://127.0.0.1:11434/api/chat",
        "temperature": 0,
        "context_tokens": 4096,
        "max_output_tokens": 500,
        "thinking": False,
        "retrieval_candidate_count": len(evidence),
        "examples_per_candidate_max": 3,
        "prompt_characters": len(system) + len(user),
        "wall_ms": elapsed,
        "prompt_tokens": decoded.get("prompt_eval_count"),
        "generated_tokens": decoded.get("eval_count"),
        "raw_response": content,
    }
    return findings, meta


def clamp_confidence(value: Any) -> float | None:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return None


def evaluate(findings: list[dict[str, Any]], truth: dict[str, Any]) -> list[dict[str, Any]]:
    labels = truth["record_labels"]
    profiles = truth["profiles"]
    scored = []
    for finding in findings:
        ids = finding.get("evidence_ids", [])
        counts = Counter(labels.get(rid) for rid in ids if labels.get(rid))
        truth_theme, support = counts.most_common(1)[0] if counts else (None, 0)
        purity = support / max(1, len(ids))
        spans_platforms = len(finding.get("platforms", [])) >= 2
        evidence_supported = bool(
            truth_theme and support >= 2 and purity >= 0.55 and spans_platforms
        )
        truth_supported = bool(evidence_supported and support >= 3)
        claim_text = str(finding.get("claim", "")).casefold()
        negated_trend = any(
            phrase in claim_text for phrase in ("no clear trend", "no trend", "not trending")
        )
        mentions_growth = any(
            word in claim_text
            for word in ("grow", "growth", "increas", "ris", "upward", "uptick", "gaining")
        )
        mentions_fading = any(
            word in claim_text for word in ("fad", "declin", "decreas", "downward", "taper", "drop")
        )
        trend_claim = (
            None
            if negated_trend or not (mentions_growth or mentions_fading)
            else (
                "mixed"
                if mentions_growth and mentions_fading
                else "growing"
                if mentions_growth
                else "fading"
            )
        )
        expected_pattern = profiles.get(truth_theme, {}).get("pattern") if truth_theme else None
        claimed_platforms = {platform for platform in PLATFORMS if platform in claim_text}
        platform_claim_consistent = None
        if "all four" in claim_text or "all platforms" in claim_text:
            platform_claim_consistent = len(finding.get("platforms", [])) == len(PLATFORMS)
        elif claimed_platforms:
            platform_claim_consistent = claimed_platforms <= set(finding.get("platforms", []))
        scored.append(
            {
                **finding,
                "truth_theme": truth_theme,
                "truth_support_count": support,
                "evidence_purity": round(purity, 3),
                "grounded_correct": truth_supported,
                "evidence_supported": evidence_supported,
                "insufficient_evidence": evidence_supported and not truth_supported,
                "false_discovery": not evidence_supported,
                "evidence_status": "strong"
                if truth_supported
                else "tentative"
                if evidence_supported
                else "unsupported",
                "trend_claim": trend_claim,
                "trend_correct": bool(trend_claim and trend_claim == expected_pattern)
                if trend_claim
                else None,
                "platform_claim_consistent": platform_claim_consistent,
                "expected_usefulness_0_2": profiles.get(truth_theme, {}).get("utility", 0)
                if truth_theme
                else 0,
                "semantic_baseline_equivalent": bool(
                    truth_theme
                    and finding.get("method") == "ollama_retrieval_synthesis"
                    and truth_theme
                    in {
                        f.get("topic")
                        for f in findings
                        if f.get("method") == "semantic_curated_alias_lexicon"
                    }
                ),
            }
        )
    return scored


def write_outputs(
    size_name: str,
    records: list[dict[str, Any]],
    deterministic_findings: list[dict[str, Any]],
    semantic_findings: list[dict[str, Any]],
    llm_findings: list[dict[str, Any]],
    llm_meta: dict[str, Any],
    truth: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    all_findings = deterministic_findings + semantic_findings + llm_findings
    scored = evaluate(all_findings, truth)
    public_by_id = {record["record_id"]: record for record in records}
    for finding in scored:
        cited_records = [
            public_by_id[record_id]
            for record_id in finding.get("evidence_ids", [])
            if record_id in public_by_id
        ]
        if finding.get("method") == "ollama_retrieval_synthesis":
            finding["model_evidence_type_claimed"] = finding.get("evidence_type")
        finding["evidence"] = [
            {
                "record_id": record["record_id"],
                "platform": record["platform"],
                "date": record["timestamp"][:10],
                "title": record["title"],
                "evidence_type": record["evidence_type"],
                "source_file": record["source_file"],
                "source_locator": record["source_locator"],
            }
            for record in cited_records
        ]
        finding["actual_evidence_types"] = sorted(
            {record["evidence_type"] for record in cited_records}
        )
        claimed_type = str(finding.get("model_evidence_type_claimed", "")).casefold()
        actual_types = set(finding["actual_evidence_types"])
        if not claimed_type:
            finding["evidence_type_consistent"] = None
        elif claimed_type in actual_types:
            finding["evidence_type_consistent"] = True
        elif "mixed" in claimed_type:
            finding["evidence_type_consistent"] = len(actual_types) > 1
        elif "cross_platform" in claimed_type:
            finding["evidence_type_consistent"] = len(finding.get("platforms", [])) > 1
        elif "observed_activity" in claimed_type:
            finding["evidence_type_consistent"] = bool(actual_types) and all(
                evidence_type.startswith("observed_") for evidence_type in actual_types
            )
        else:
            finding["evidence_type_consistent"] = False
    truth_platforms: dict[str, set[str]] = defaultdict(set)
    truth_counts: Counter[str] = Counter()
    for record in records:
        theme = truth["record_labels"].get(record["record_id"])
        if theme:
            truth_counts[theme] += 1
            truth_platforms[theme].add(record["platform"])
    eligible_themes = {
        theme
        for theme, count in truth_counts.items()
        if count >= 3 and len(truth_platforms[theme]) >= 2
    }
    # Cross-method equivalence is based on truth themes recovered by deterministic/semantic arms.
    base_themes = {
        x["truth_theme"]
        for x in scored
        if x["grounded_correct"] and x["method"] != "ollama_retrieval_synthesis"
    }
    for x in scored:
        if x["method"] == "ollama_retrieval_synthesis":
            x["baseline_equivalent"] = bool(x["truth_theme"] in base_themes)
            x["novel_beyond_baselines"] = bool(
                x["grounded_correct"] and x["truth_theme"] not in base_themes
            )
        else:
            x["baseline_equivalent"] = False
            x["novel_beyond_baselines"] = False
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "findings.json").write_text(
        json.dumps(scored, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (output_dir / "findings.csv").open("w", newline="", encoding="utf-8") as f:
        fields = [
            "method",
            "question_type",
            "question",
            "claim",
            "topic",
            "platforms",
            "record_count",
            "date_range",
            "confidence",
            "evidence_type",
            "evidence_type_consistent",
            "platform_claim_consistent",
            "evidence_ids",
            "truth_theme",
            "truth_support_count",
            "evidence_purity",
            "evidence_status",
            "evidence_supported",
            "grounded_correct",
            "insufficient_evidence",
            "false_discovery",
            "trend_claim",
            "trend_correct",
            "expected_usefulness_0_2",
            "baseline_equivalent",
            "novel_beyond_baselines",
        ]
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for item in scored:
            writer.writerow(
                {
                    **item,
                    "platforms": ";".join(item.get("platforms", [])),
                    "date_range": "..".join(item.get("date_range") or []),
                    "evidence_ids": ";".join(item.get("evidence_ids", [])),
                }
            )
    methods = {}
    for name in (
        "deterministic_exact_token",
        "semantic_curated_alias_lexicon",
        "ollama_retrieval_synthesis",
    ):
        subset = [x for x in scored if x["method"] == name]
        correct = sum(x["grounded_correct"] for x in subset)
        detected_themes = {x["truth_theme"] for x in subset if x["grounded_correct"]}
        unique_claims: dict[str, dict[str, Any]] = {}
        for item in subset:
            key = item.get("truth_theme") or str(item.get("topic", "")).casefold()
            unique_claims.setdefault(key, item)
        unique_correct = sum(item["grounded_correct"] for item in unique_claims.values())
        methods[name] = {
            "findings": len(subset),
            "grounded_correct": correct,
            "false_discoveries": sum(x["false_discovery"] for x in subset),
            "insufficient_evidence": sum(x["insufficient_evidence"] for x in subset),
            "evidence_supported": sum(x["evidence_supported"] for x in subset),
            "precision": round(correct / len(subset), 3) if subset else None,
            "unique_claims": len(unique_claims),
            "unique_grounded_correct": unique_correct,
            "unique_false_discoveries": sum(
                item["false_discovery"] for item in unique_claims.values()
            ),
            "unique_evidence_supported": sum(
                item["evidence_supported"] for item in unique_claims.values()
            ),
            "unique_precision": round(
                sum(item["evidence_supported"] for item in unique_claims.values())
                / len(unique_claims),
                3,
            )
            if unique_claims
            else None,
            "eligible_truth_themes": len(eligible_themes),
            "detected_truth_themes": len(detected_themes & eligible_themes),
            "recall": round(len(detected_themes & eligible_themes) / len(eligible_themes), 3)
            if eligible_themes
            else None,
            "useful_grounded_findings": sum(
                x["grounded_correct"] and x["expected_usefulness_0_2"] >= 2 for x in subset
            ),
            "explicit_trend_claims": sum(x["trend_claim"] is not None for x in subset),
            "correct_directional_trend_claims": sum(x["trend_correct"] is True for x in subset),
            "evidence_type_mismatches": sum(
                x.get("evidence_type_consistent") is False for x in subset
            ),
            "platform_claim_mismatches": sum(
                x.get("platform_claim_consistent") is False for x in subset
            ),
            "novel_beyond_baselines": sum(x.get("novel_beyond_baselines", False) for x in subset),
        }
    summary = {
        "dataset": size_name,
        "synthetic_only": True,
        "analyzed_records": len(records),
        "date_span": [
            min(r["timestamp"] for r in records)[:10],
            max(r["timestamp"] for r in records)[:10],
        ]
        if records
        else [],
        "platform_counts": dict(Counter(r["platform"] for r in records)),
        "methods": methods,
        "llm": llm_meta,
        "disclaimers": [
            "No finding is evidence of causation or ad targeting.",
            "AI outputs are measured against hidden synthetic truth and may hallucinate.",
        ],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ARTIFACTS)
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument(
        "--skip-llm", action="store_true", help="Run only deterministic and semantic arms"
    )
    parser.add_argument(
        "--rescore-existing",
        action="store_true",
        help="Re-evaluate saved findings without regenerating or calling Ollama",
    )
    parser.add_argument("--sizes", nargs="+", choices=tuple(SIZES), default=list(SIZES))
    args = parser.parse_args()
    summaries = []
    questions = (
        "1) What recurring interests have multi-service evidence and might be useful to explore? "
        "2) Which supported themes appear to grow or fade over the year? Give dates and uncertainty. "
        "3) Which apparent overlaps are weak, sparse, ambiguous, or misleading? "
        "Return at most 3 total findings, one per question_type 1, 2, or 3, and avoid unsupported specifics."
    )
    for size_name in args.sizes:
        dataset_dir = args.output / "datasets" / size_name
        if not args.rescore_existing and size_name == args.sizes[0]:
            prepare_datasets(args.output / "datasets")
        # Deliberately load only public platform files. The truth path is not opened until below.
        records = load_public(dataset_dir)
        if args.rescore_existing:
            saved_findings = json.loads(
                (args.output / "results" / size_name / "findings.json").read_text(encoding="utf-8")
            )
            baseline_d = [f for f in saved_findings if f["method"] == "deterministic_exact_token"]
            baseline_s = [
                f for f in saved_findings if f["method"] == "semantic_curated_alias_lexicon"
            ]
            llm_findings = [
                f for f in saved_findings if f["method"] == "ollama_retrieval_synthesis"
            ]
            llm_meta = json.loads(
                (args.output / "results" / size_name / "summary.json").read_text(encoding="utf-8")
            ).get("llm", {})
        else:
            baseline_d = deterministic(records)
            baseline_s = semantic(records)
            if args.skip_llm:
                llm_findings, llm_meta = [], {"skipped": True}
            else:
                llm_findings, question_meta = llm_assisted(
                    records, args.model, args.timeout, questions
                )
                llm_meta = [question_meta]
        truth = json.loads((dataset_dir / "ground_truth.json").read_text(encoding="utf-8"))
        summary = write_outputs(
            size_name,
            records,
            baseline_d,
            baseline_s,
            llm_findings,
            llm_meta,
            truth,
            args.output / "results" / size_name,
        )
        summaries.append(summary)
        llm_wall_ms = (
            [item.get("wall_ms") for item in llm_meta if item.get("wall_ms") is not None]
            if isinstance(llm_meta, list)
            else None
        )
        print(
            json.dumps(
                {
                    "dataset": size_name,
                    "records": len(records),
                    "methods": summary["methods"],
                    "llm_wall_ms": llm_wall_ms,
                },
                ensure_ascii=False,
            )
        )
    (args.output / "summary_all.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Apply Ruff formatting throughout this file only. Do not alter logic, names, strings, or behavior.
