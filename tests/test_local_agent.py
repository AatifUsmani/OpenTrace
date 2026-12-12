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
    MAX_TOOL_RESULT_CHARS,
    OllamaClient,
    OllamaUnavailable,
    RelateResearchAgent,
    _cloud_http_error_code,
)
from opentrace.instagram.relate_store import RelateStore

FIXTURES = Path(__file__).parent / "fixtures" / "instagram"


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
    tool_responses: list[dict[str, object]] = []

    def chat(messages, tools):
        calls.append(tools)
        tool_responses.extend(message for message in messages if message.get("role") == "tool")
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [{"function": {"name": "get_advertisers", "arguments": {}}}],
            }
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
    assert len(calls) == 2
    assert calls[0][0]["function"]["name"] == "get_advertisers"
    assert calls[1] == []
    assert {tool["function"]["name"] for tool in calls[0]} == {
        "get_advertisers",
        "get_ad_categories",
        "get_saved_post_summary",
        "get_thematic_overlaps",
    }
    assert answer["evidence"][0]["record_id"]
    assert tool_responses[0]["tool_name"] == "get_advertisers"


def test_local_agent_can_explain_synthetic_theme_overlap_with_both_sources(
    tmp_path: Path,
) -> None:
    store = RelateStore(tmp_path / "graph")
    for filename in (
        "advertisers_using_your_activity_or_information.json",
        "other_categories_used_to_reach_you.json",
        "saved_posts.json",
    ):
        import_fixture(store, filename)

    tool_results: list[dict[str, object]] = []

    def chat(messages, _tools):
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        if not tool_messages:
            return {
                "content": "",
                "tool_calls": [{"function": {"name": "get_thematic_overlaps", "arguments": {}}}],
            }
        tool_results.append(json.loads(tool_messages[-1]["content"]))
        return {
            "content": (
                "There is a possible gardening theme in these synthetic records, but this exact "
                "word overlap does not establish a targeting or causal link."
            )
        }

    answer = RelateResearchAgent(store, chat=chat).answer(
        "Do my saved posts overlap with advertiser names or ad categories?"
    )

    assert answer["status"] == "answered"
    assert answer["evidence_class"] == "calculated"
    assert "does not show" in answer["limitation"]
    result = tool_results[0]
    assert any("gardening" in item["shared_terms"] for item in result["candidates"])
    assert "does not show" in result["limitation"]
    assert {item["source_file"] for item in answer["evidence"]} == {
        "saved_posts.json",
        "advertisers_using_your_activity_or_information.json",
        "other_categories_used_to_reach_you.json",
    }
    assert {item["source_file"] for item in result["records"]} == {
        "saved_posts.json",
        "advertisers_using_your_activity_or_information.json",
        "other_categories_used_to_reach_you.json",
    }


def test_local_agent_abstains_when_thematic_tool_finds_no_overlaps(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    import_fixture(store, "saved_posts.json")

    def chat(messages, _tools):
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [{"function": {"name": "get_thematic_overlaps", "arguments": {}}}],
            }
        return {"content": "There is definitely a link."}

    answer = RelateResearchAgent(store, chat=chat).answer(
        "Do my saved posts overlap with advertisers?"
    )

    assert answer["status"] == "abstained"
    assert answer["evidence"] == []


def test_thematic_tool_output_bound_keeps_only_cited_candidates() -> None:
    records = [
        {"record_id": f"record-{index}", "name": "invented " + "detail " * 100}
        for index in range(110)
    ]
    candidates = [
        {
            "saved_post": f"record-{index}",
            "ad_record": f"record-{index + 1}",
            "shared_terms": ["invented"],
        }
        for index in range(109)
    ]

    bounded = RelateResearchAgent._bounded_tool_result(
        {"evidence_class": "calculated", "records": records, "candidates": candidates}
    )

    assert len(json.dumps(bounded, separators=(",", ":"))) <= MAX_TOOL_RESULT_CHARS
    record_ids = {record["record_id"] for record in bounded["records"]}
    assert all(
        candidate["saved_post"] in record_ids and candidate["ad_record"] in record_ids
        for candidate in bounded["candidates"]
    )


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
