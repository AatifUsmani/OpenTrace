"""Mocked coverage for local model tool selection and evidence grounding."""

import json
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from opentrace.instagram.adapters import parse_instagram_json
from opentrace.instagram.local_agent import (
    CloudConfigMissing,
    CloudRequestFailed,
    InvalidModelResponse,
    OllamaClient,
    OllamaUnavailable,
    RelateResearchAgent,
    _cloud_http_error_code,
)
from opentrace.instagram.relate_store import RelateStore
from opentrace.instagram.synthetic_demo import synthetic_demo_records

FIXTURES = Path(__file__).parent / "fixtures" / "instagram"


def test_synthetic_demo_has_242_records_with_unique_source_locators() -> None:
    records = synthetic_demo_records()
    locators_by_file: dict[str, list[str]] = {}

    for record in records:
        locators_by_file.setdefault(str(record["source_file"]), []).append(
            str(record["source_locator"])
        )

    assert len(records) == 242
    assert all(len(locators) == len(set(locators)) for locators in locators_by_file.values())


def test_deterministic_mode_answers_with_relational_citations_without_chat(
    tmp_path: Path,
) -> None:
    store = RelateStore(tmp_path / "deterministic-graph")
    import_fixture(store, "advertisers_using_your_activity_or_information.json")

    def forbidden_chat(_messages, _tools):
        raise AssertionError("deterministic mode must not call a model")

    answer = RelateResearchAgent(store, chat=forbidden_chat).answer(
        "Which advertisers appear?", mode="deterministic"
    )

    assert answer["status"] == "answered"
    assert answer["mode"] == "deterministic"
    assert answer["model"] == "Deterministic"
    assert "platform-reported advertiser" in answer["answer"]
    assert len(answer["evidence"]) == 3


def test_deterministic_mode_abstains_for_unmapped_questions(tmp_path: Path) -> None:
    agent = RelateResearchAgent(RelateStore(tmp_path / "unmapped-graph"))

    answer = agent.answer("What is the weather today?", mode="deterministic")

    assert answer["status"] == "abstained"
    assert answer["mode"] == "deterministic"
    assert answer["evidence"] == []


def test_cloud_mode_requires_explicit_configuration(tmp_path: Path) -> None:
    agent = RelateResearchAgent(RelateStore(tmp_path / "cloud-graph"), cloud_api_key=None)

    with pytest.raises(CloudConfigMissing, match="cloud_config_missing"):
        agent.answer("Which advertisers appear?", mode="cloud")


def test_cloud_mode_sends_only_question_and_bounded_relate_evidence(
    tmp_path: Path, monkeypatch
) -> None:
    store = RelateStore(tmp_path / "cloud-graph")
    import_fixture(store, "advertisers_using_your_activity_or_information.json")
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return b'{"choices":[{"message":{"content":"The export lists advertisers."}}]}'

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        captured["authorization"] = request.get_header("Authorization")
        return FakeResponse()

    monkeypatch.setattr("opentrace.instagram.local_agent.urlopen", fake_urlopen)
    answer = RelateResearchAgent(store, cloud_model="test-cloud-model").answer(
        "Which advertisers appear?",
        mode="cloud",
        cloud_api_key="test-secret",
        cloud_model="gpt-4o",
    )

    payload = captured["payload"]
    user_message = json.loads(payload["messages"][1]["content"])
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["timeout"] == 30
    assert payload["model"] == "gpt-4o"
    assert user_message["question"] == "Which advertisers appear?"
    assert len(user_message["evidence"]["records"]) == 3
    assert answer["mode"] == "cloud"
    assert answer["model"] == "gpt-4o"
    assert isinstance(answer["provider_latency_ms"], int)
    assert answer["cloud_disclosure"].startswith("Question and bounded retrieved evidence")
    assert len(answer["evidence"]) == 3


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (401, {"error": {"message": "bad key"}}, "cloud_invalid_api_key"),
        (
            429,
            {"error": {"code": "insufficient_quota", "message": "quota"}},
            "cloud_insufficient_quota",
        ),
        (429, {"error": {"message": "slow down"}}, "cloud_rate_limited"),
        (400, {"error": {"code": "model_not_found"}}, "cloud_model_not_found"),
        (403, {"error": {"message": "forbidden"}}, "cloud_model_access_denied"),
    ],
)
def test_cloud_provider_errors_are_mapped_to_safe_codes(status, body, expected) -> None:
    error = HTTPError(
        "https://api.openai.com/v1/chat/completions",
        status,
        "failure",
        {},
        BytesIO(json.dumps(body).encode()),
    )

    assert _cloud_http_error_code(error) == expected


def test_cloud_request_timeout_has_cloud_specific_error(tmp_path: Path, monkeypatch) -> None:
    store = RelateStore(tmp_path / "cloud-timeout")
    import_fixture(store, "advertisers_using_your_activity_or_information.json")

    def timeout(*_args, **_kwargs):
        raise TimeoutError("provider timeout")

    monkeypatch.setattr("opentrace.instagram.local_agent.urlopen", timeout)
    agent = RelateResearchAgent(store, cloud_api_key="test-key")

    with pytest.raises(CloudRequestFailed, match="cloud_timeout"):
        agent.answer("Which advertisers appear?", mode="cloud")


def import_fixture(store: RelateStore, filename: str) -> None:
    document = json.loads((FIXTURES / filename).read_text(encoding="utf-8"))
    parsed = parse_instagram_json(filename, document)
    assert parsed.accepted
    store.import_records(parsed.records)


def test_local_agent_uses_approved_relate_tool_and_cites_retrieved_records(
    tmp_path: Path,
) -> None:
    store = RelateStore(tmp_path / "graph")
    import_fixture(store, "advertisers_using_your_activity_or_information.json")
    calls: list[list[dict[str, object]]] = []
    retrieved: list[dict[str, object]] = []

    def chat(messages, tools):
        calls.append(tools)
        payload = json.loads(messages[-1]["content"])
        retrieved.append(json.loads(payload["retrieved_evidence"]))
        return {"content": "The imported export lists three advertiser records."}

    answer = RelateResearchAgent(store, chat=chat, model_name="test-model").answer(
        "Which advertisers appear?"
    )

    assert answer["status"] == "answered"
    assert answer["evidence_class"] == "platform_reported"
    assert len(answer["evidence"]) == 3
    assert {item["source_file"] for item in answer["evidence"]} == {
        "advertisers_using_your_activity_or_information.json"
    }
    assert len(calls) == 1
    assert calls == [[]]
    assert retrieved[0]["records"]
    assert answer["evidence"][0]["record_id"]
    assert all(
        record["source_file"] == "advertisers_using_your_activity_or_information.json"
        for record in retrieved[0]["records"]
    )


@pytest.mark.parametrize("mode", ["deterministic", "local", "cloud"])
def test_ask_rejects_literal_name_overlap_as_evidence(tmp_path: Path, mode: str) -> None:
    store = RelateStore(tmp_path / "graph")
    for filename in (
        "advertisers_using_your_activity_or_information.json",
        "other_categories_used_to_reach_you.json",
        "saved_posts.json",
    ):
        import_fixture(store, filename)

    def forbidden_chat(_messages, _tools):
        raise AssertionError("literal name overlaps must never be passed to a model")

    answer = RelateResearchAgent(store, chat=forbidden_chat).answer(
        "Do my saved posts overlap with advertiser names or ad categories?", mode=mode
    )

    assert answer["status"] == "abstained"
    assert answer["evidence"] == []
    assert answer["mode"] == mode
    assert "does not use literal shared words" in answer["answer"]
    assert answer["evidence"] == []


def test_ai_connection_suggestions_are_bounded_cited_and_reviewable(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    store.import_synthetic_records(synthetic_demo_records())
    captured: list[dict[str, object]] = []
    suggested_pair: tuple[str, str] = ("", "")

    def fake_chat(messages, tools):
        nonlocal suggested_pair
        assert tools == []
        prompt = json.loads(messages[1]["content"])
        captured.extend(prompt["records"])
        activity_records = [item for item in captured if item["side"] == "activity"]
        profile_records = [item for item in captured if item["side"] == "profile"]
        existing_pairs = {
            (item["activity"]["record_id"], item["profile"]["record_id"])
            for item in store.calculated_connections()
        }
        suggested_pair = next(
            (activity["record_id"], profile["record_id"])
            for activity in activity_records
            for profile in profile_records
            if (activity["record_id"], profile["record_id"]) not in existing_pairs
        )
        return {
            "content": json.dumps(
                {
                    "suggestions": [
                        {
                            "activity_id": suggested_pair[0],
                            "profile_id": suggested_pair[1],
                            "theme": "cycling",
                            "explanation": (
                                "Both records mention cycling-related wording; this is a "
                                "possible thematic association only."
                            ),
                            "confidence": 0.62,
                        },
                        {
                            "activity_id": "made-up-record",
                            "profile_id": suggested_pair[1],
                            "theme": "fabricated",
                            "explanation": "Unsupported record IDs must be discarded.",
                            "confidence": 0.99,
                        },
                        {
                            "activity_id": suggested_pair[0],
                            "profile_id": suggested_pair[1],
                            "theme": "gardening",
                            "explanation": "This saved item caused the gardening ad category.",
                            "confidence": 0.98,
                        },
                    ]
                }
            )
        }

    agent = RelateResearchAgent(store, chat=fake_chat, model_name="test-model")
    result = agent.suggest_connections()

    assert 0 < len(captured) <= 40
    assert len(result["ai_suggested"]) == 1
    suggestion = result["ai_suggested"][0]
    assert suggestion["method"] == "bounded_graph_llm_v1"
    assert suggestion["evidence_ids"] == list(suggested_pair)
    assert suggestion["source_file"].endswith(".json")
    assert suggestion["target_file"] in {"ad-categories.json", "advertisers.json"}
    assert store.review_ai_suggestion(str(suggestion["id"]), "accepted")
    assert store.ai_suggestions()[0]["review_status"] == "accepted"


def test_ai_suggestions_use_the_extended_client_timeout_and_compact_json(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "suggestion-timeout")
    store.import_synthetic_records(synthetic_demo_records())
    captured: dict[str, object] = {}

    class CapturingClient:
        timeout = 45
        model = "test-model"

        def chat(self, messages, tools, *, timeout=None, num_predict=300, json_format=False):
            captured.update(
                timeout=timeout,
                num_predict=num_predict,
                json_format=json_format,
                tools=tools,
                prompt=messages[1]["content"],
                system=messages[0]["content"],
            )
            return {"content": '{"suggestions":[]}'}

    result = RelateResearchAgent(store, client=CapturingClient()).suggest_connections()

    assert result["ai_suggested"] == []
    assert 179.9 < captured["timeout"] <= 180
    assert captured["num_predict"] == 1024
    assert captured["json_format"] is True
    assert captured["tools"] == []
    prompt = json.loads(captured["prompt"])
    assert len(prompt["records"]) <= 8
    assert "at most 3" in captured["system"]


def test_ai_suggestions_retry_truncation_with_smaller_context(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "suggestion-retry")
    store.import_synthetic_records(synthetic_demo_records())
    requests: list[tuple[int, int]] = []

    class TruncatesOnceClient:
        timeout = 45
        model = "test-model"

        def chat(self, messages, _tools, *, timeout=None, num_predict=300, json_format=False):
            records = json.loads(messages[1]["content"])["records"]
            requests.append((len(records), num_predict))
            if len(requests) == 1:
                raise InvalidModelResponse("ollama_response_truncated")
            return {"content": '{"suggestions":[]}'}

    result = RelateResearchAgent(store, client=TruncatesOnceClient()).suggest_connections()

    assert requests == [(8, 1024), (4, 512)]
    assert result["ai_suggested"] == []
    assert "suggestion_warning" not in result


def test_ai_suggestions_report_repeated_truncation_without_http_failure(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "suggestion-repeated-truncation")
    store.import_synthetic_records(synthetic_demo_records())
    calls = 0

    class AlwaysTruncatesClient:
        timeout = 45
        model = "test-model"

        def chat(self, _messages, _tools, *, timeout=None, num_predict=300, json_format=False):
            nonlocal calls
            calls += 1
            raise InvalidModelResponse("ollama_response_truncated")

    result = RelateResearchAgent(store, client=AlwaysTruncatesClient()).suggest_connections()

    assert calls == 2
    assert result["ai_suggested"] == []
    assert "cut off its suggestion twice" in result["suggestion_warning"]


@pytest.mark.parametrize(
    "question",
    [
        "Which themes connect my activity to the demo ad profile?",
        "What activity appears across platforms, and when?",
        "How many saved posts are in this graph?",
    ],
)
def test_ask_local_retrieves_demo_evidence_for_suggested_questions(
    tmp_path: Path, question: str
) -> None:
    store = RelateStore(tmp_path / "ask-demo")
    store.import_synthetic_records(synthetic_demo_records())

    def fake_chat(messages, tools):
        assert tools == []
        payload = json.loads(messages[1]["content"])
        evidence = json.loads(payload["retrieved_evidence"])
        assert evidence["records"]
        return {"content": "The retrieved synthetic records support this bounded answer."}

    answer = RelateResearchAgent(store, chat=fake_chat, model_name="test-model").answer(
        question, mode="local"
    )

    assert answer["status"] == "answered"
    assert answer["evidence"]
    assert answer["mode"] == "local"


def test_local_agent_abstains_when_selected_tool_finds_no_evidence(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "empty-graph")

    def chat(messages, _tools):
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [{"function": {"name": "get_saved_post_summary", "arguments": {}}}],
            }
        return {"content": "There are definitely 42 saved posts."}

    answer = RelateResearchAgent(store, chat=chat).answer("How many saved posts?")

    assert answer["status"] == "abstained"
    assert answer["evidence_class"] == "unavailable"
    assert answer["evidence"] == []
    assert "can't determine" in answer["answer"]


def test_local_agent_rejects_unknown_tool_and_malformed_arguments(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")

    def unknown_tool(_messages, _tools):
        return {"content": "", "tool_calls": [{"function": {"name": "run_cypher"}}]}

    with pytest.raises(InvalidModelResponse, match="ollama_unknown_tool"):
        RelateResearchAgent(store, chat=unknown_tool).answer("Read my export")

    def invalid_arguments(_messages, _tools):
        return {
            "content": "",
            "tool_calls": [
                {"function": {"name": "get_advertisers", "arguments": {"query": "MATCH"}}}
            ],
        }

    with pytest.raises(InvalidModelResponse, match="ollama_invalid_tool_arguments"):
        RelateResearchAgent(store, chat=invalid_arguments).answer("Read my export")


def test_local_agent_rejects_malformed_model_message(tmp_path: Path) -> None:
    agent = RelateResearchAgent(RelateStore(tmp_path / "graph"), chat=lambda _m, _t: [])

    with pytest.raises(InvalidModelResponse, match="ollama_invalid_response"):
        agent.answer("Question")


def test_ollama_client_only_allows_loopback_and_reports_unavailable(monkeypatch) -> None:
    with pytest.raises(ValueError, match="loopback only"):
        OllamaClient(base_url="http://example.com:11434")
    with pytest.raises(ValueError, match="loopback only"):
        OllamaClient(base_url="http://127.0.0.1:11434/forwarded")

    def unavailable(*_args, **_kwargs):
        raise URLError("local service is not running")

    monkeypatch.setattr("opentrace.instagram.local_agent.urlopen", unavailable)
    with pytest.raises(OllamaUnavailable, match="ollama_unavailable"):
        OllamaClient().chat([], [])


def test_ollama_client_uses_bounded_context_and_disables_thinking(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"message":{"content":"ready"}}'

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("opentrace.instagram.local_agent.urlopen", fake_urlopen)
    message = OllamaClient().chat([], [])

    assert message["content"] == "ready"
    assert captured["timeout"] == 45
    assert captured["payload"]["model"] == "qwen3.5:9b"
    assert captured["payload"]["think"] is False
    assert captured["payload"]["options"]["num_ctx"] == 4096


def test_ollama_client_rejects_truncated_completion(monkeypatch) -> None:
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"message":{"content":"cut off"},"done_reason":"length"}'

    monkeypatch.setattr(
        "opentrace.instagram.local_agent.urlopen", lambda *_args, **_kwargs: FakeResponse()
    )

    with pytest.raises(InvalidModelResponse, match="ollama_response_truncated"):
        OllamaClient().chat([], [])
