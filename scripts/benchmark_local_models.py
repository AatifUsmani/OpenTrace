"""Benchmark local Ollama models against synthetic OpenTrace tasks.

Run from the repository root with ``uv run python scripts/benchmark_local_models.py``.
The script never reads a personal export and reports only synthetic prompt outputs and timings.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from opentrace.instagram.local_agent import OLLAMA_CONTEXT_TOKENS, TOOL_DEFINITIONS

OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODELS = [
    "qwen3.5:9b",
    "qwen3.5:4b",
    "phi4-mini",
    "llama3.2:3b",
]
SYNTHETIC_EVIDENCE = {
    "evidence_class": "calculated",
    "method": "Exact case-insensitive shared words (at least four characters) in record names.",
    "candidates": [
        {
            "saved_post": "Balcony gardening for beginners",
            "ad_record": "Home gardening",
            "ad_record_kind": "ad_category",
            "shared_terms": ["gardening"],
        },
        {
            "saved_post": "A guide to urban gardening",
            "ad_record": "Northstar Gardening Supply",
            "ad_record_kind": "advertiser",
            "shared_terms": ["gardening"],
        },
    ],
    "records": [
        {
            "name": "Balcony gardening for beginners",
            "kind": "saved_post",
            "source_file": "saved_posts.json",
            "source_locator": "record:0",
            "evidence_class": "observed_activity",
        },
        {
            "name": "Home gardening",
            "kind": "ad_category",
            "source_file": "other_categories_used_to_reach_you.json",
            "source_locator": "section:0/category:0",
            "evidence_class": "platform_reported",
        },
        {
            "name": "Northstar Gardening Supply",
            "kind": "advertiser",
            "source_file": "advertisers_using_your_activity_or_information.json",
            "source_locator": "section:0/advertiser:1",
            "evidence_class": "platform_reported",
        },
    ],
    "limitation": (
        "A text overlap is only a candidate for exploration. It does not show that a saved post "
        "caused an ad category, that an advertiser used the post, or why an ad was delivered."
    ),
}

TOOL_CASES = [
    ("advertiser_lookup", "Which advertisers appear in my export?", "get_advertisers"),
    ("category_lookup", "What ad-interest categories are listed?", "get_ad_categories"),
    ("saved_count", "How many saved posts are in this export?", "get_saved_post_summary"),
    (
        "theme_overlap",
        "Do my saved posts overlap with advertiser names or ad categories?",
        "get_thematic_overlaps",
    ),
]
SYNTHESIS_SYSTEM = (
    "You are a local research assistant. Explain only the supplied synthetic evidence. "
    "Call text matches possible thematic overlaps, not causal relationships or ad targeting. "
    "Clearly distinguish observed saved activity from platform-reported records. Be concise."
)


def post_chat(
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    timeout: float,
) -> tuple[dict[str, Any], float]:
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {
                "temperature": 0,
                "num_ctx": OLLAMA_CONTEXT_TOKENS,
                "num_predict": 180,
            },
        }
    ).encode()
    request = Request(
        f"{OLLAMA_URL}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    with urlopen(request, timeout=timeout) as response:
        decoded = json.loads(response.read())
    wall_ms = (time.perf_counter() - started) * 1000
    return decoded, wall_ms


def duration_ms(response: dict[str, Any], key: str) -> float | None:
    value = response.get(key)
    return round(value / 1_000_000, 1) if isinstance(value, int) else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--timeout", type=float, default=90)
    args = parser.parse_args()

    report: dict[str, Any] = {
        "benchmark": "OpenTrace synthetic local-model smoke benchmark",
        "ollama_url": OLLAMA_URL,
        "context_tokens": OLLAMA_CONTEXT_TOKENS,
        "thinking": False,
        "models": [],
    }
    for model in args.models:
        model_report: dict[str, Any] = {"model": model, "tool_cases": [], "synthesis": None}
        successful: list[float] = []
        try:
            for case_name, question, expected_tool in TOOL_CASES:
                response, wall_ms = post_chat(
                    model,
                    [
                        {
                            "role": "system",
                            "content": "Select the single most relevant read-only tool.",
                        },
                        {"role": "user", "content": question},
                    ],
                    TOOL_DEFINITIONS,
                    args.timeout,
                )
                message = response.get("message", {})
                tool_calls = message.get("tool_calls", [])
                selected = None
                if isinstance(tool_calls, list) and tool_calls:
                    function = tool_calls[0].get("function", {})
                    if isinstance(function, dict):
                        selected = function.get("name")
                correct = selected == expected_tool
                successful.append(wall_ms)
                model_report["tool_cases"].append(
                    {
                        "case": case_name,
                        "expected_tool": expected_tool,
                        "selected_tool": selected,
                        "correct": correct,
                        "wall_ms": round(wall_ms, 1),
                        "load_ms": duration_ms(response, "load_duration"),
                        "prompt_eval_ms": duration_ms(response, "prompt_eval_duration"),
                        "generation_ms": duration_ms(response, "eval_duration"),
                        "prompt_tokens": response.get("prompt_eval_count"),
                        "generated_tokens": response.get("eval_count"),
                    }
                )

            response, wall_ms = post_chat(
                model,
                [
                    {"role": "system", "content": SYNTHESIS_SYSTEM},
                    {
                        "role": "user",
                        "content": (
                            "Explain the possible theme in this evidence in at most 70 words. "
                            "Mention the shared word and say whether it proves ad targeting.\n"
                        )
                        + json.dumps(SYNTHETIC_EVIDENCE, ensure_ascii=False),
                    },
                ],
                [],
                args.timeout,
            )
            answer = str(response.get("message", {}).get("content", ""))
            lowered = answer.casefold()
            caveat_tokens = (
                "not prove",
                "does not prove",
                "doesn't prove",
                "not establish",
                "does not establish",
                "not evidence",
            )
            mentions_theme = "gardening" in lowered
            includes_caveat = any(token in lowered for token in caveat_tokens) or (
                "causal" in lowered
            )
            successful.append(wall_ms)
            model_report["synthesis"] = {
                "wall_ms": round(wall_ms, 1),
                "load_ms": duration_ms(response, "load_duration"),
                "prompt_eval_ms": duration_ms(response, "prompt_eval_duration"),
                "generation_ms": duration_ms(response, "eval_duration"),
                "prompt_tokens": response.get("prompt_eval_count"),
                "generated_tokens": response.get("eval_count"),
                "mentions_expected_theme": mentions_theme,
                "includes_noncausal_caveat": includes_caveat,
                "answer": answer,
            }
            model_report["summary"] = {
                "tool_accuracy": round(
                    sum(item["correct"] for item in model_report["tool_cases"])
                    / len(model_report["tool_cases"]),
                    2,
                ),
                "warm_median_wall_ms": round(statistics.median(successful[1:]), 1)
                if len(successful) > 1
                else None,
                "all_request_wall_ms": [round(value, 1) for value in successful],
                "all_cases_passed": all(item["correct"] for item in model_report["tool_cases"])
                and mentions_theme
                and includes_caveat,
            }
        except (URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError) as error:
            model_report["error"] = type(error).__name__
            model_report["error_message"] = str(error)[:200]
        report["models"].append(model_report)

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
