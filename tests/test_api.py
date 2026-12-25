"""Local API tests use invented fixture data and a temporary Relate store."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

import opentrace.api as api
from opentrace.instagram.local_agent import OllamaUnavailable, RelateResearchAgent
from opentrace.instagram.service import InstagramService

FIXTURES = Path(__file__).parent / "fixtures" / "instagram"


def test_preview_import_overview_graph_and_evidence_are_local_and_connected(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))
    client = TestClient(api.app)
    fixture = (FIXTURES / "saved_posts.json").read_bytes()

    preview = client.post("/api/preview", params={"filename": "saved_posts.json"}, content=fixture)
    imported = client.post("/api/import", params={"filename": "saved_posts.json"}, content=fixture)
    repeated = client.post("/api/import", params={"filename": "saved_posts.json"}, content=fixture)

    assert preview.status_code == 200
    assert preview.json()["records_ready"] == 4
    assert preview.json()["evidence_classes"] == ["observed_activity"]
    assert imported.status_code == 200
    assert imported.json()["records_processed"] == 4
    assert repeated.json()["coverage"]["saved_posts"] == 4

    overview = client.get("/api/overview").json()
    graph = client.get("/api/graph").json()
    saved = next(node for node in graph["nodes"] if node["kind"] == "SavedItem")
    evidence = client.get(f"/api/evidence/{saved['id']}")

    assert overview["insights"][0]["count"] == 4
    assert any(edge["label"] == "SUPPORTED_BY" for edge in graph["edges"])
    assert evidence.status_code == 200
    assert evidence.json()["source_file"] == "saved_posts.json"


def test_synthetic_bundle_loads_into_same_graph_and_exposes_cited_connections(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))
    client = TestClient(api.app)

    loaded = client.post("/api/demo/load")
    repeated = client.post("/api/demo/load")
    overview = client.get("/api/overview").json()
    graph = client.get("/api/graph").json()
    connections = client.get("/api/connections").json()

    assert loaded.status_code == 200
    assert loaded.json()["synthetic_only"] is True
    assert overview["synthetic_demo"] == {
        "loaded": True,
        "record_count": 242,
        "synthetic_only": True,
    }
    assert repeated.json()["synthetic_records"] == 242
    assert any(node["kind"] == "DemoRecord" for node in graph["nodes"])
    assert any(edge.get("origin") == "calculated" for edge in graph["edges"])
    assert {item["origin"] for item in connections["calculated"]} == {"calculated"}
    gardening = next(
        item for item in connections["calculated"] if item["theme"] == "home gardening"
    )
    assert gardening["activity"]["source_file"] == "saved_posts.json"
    assert gardening["profile"]["source_file"] == "ad-categories.json"
    assert gardening["evidence_ids"] == [
        gardening["activity"]["record_id"],
        gardening["profile"]["record_id"],
    ]
    evidence = client.get(f"/api/evidence/{gardening['activity']['record_id']}")
    assert evidence.status_code == 200
    assert evidence.json()["source_locator"] == gardening["activity"]["source_locator"]


def test_connection_api_persists_local_ai_suggestions_and_feedback(
    tmp_path: Path, monkeypatch
) -> None:
    service = InstagramService(tmp_path / "local-store")
    service.load_synthetic_demo()
    suggested_pair: tuple[str, str] = ("", "")

    def fake_chat(messages, _tools):
        nonlocal suggested_pair
        prompt = json.loads(messages[1]["content"])
        activity_records = [item for item in prompt["records"] if item["side"] == "activity"]
        profile_records = [item for item in prompt["records"] if item["side"] == "profile"]
        existing_pairs = {
            (item["activity"]["record_id"], item["profile"]["record_id"])
            for item in service.store.calculated_connections()
        }
        suggested_pair = next(
            (activity["record_id"], profile["record_id"])
            for activity in activity_records
            for profile in profile_records
            if (activity["record_id"], profile["record_id"]) not in existing_pairs
        )
        return {
            "content": (
                '{"suggestions":[{"activity_id":"'
                + suggested_pair[0]
                + '","profile_id":"'
                + suggested_pair[1]
                + '","theme":"possible overlap",'
                '"explanation":"Both records use cycling-related wording; '
                'this is a tentative association.",'
                '"confidence":0.61}]}'
            )
        }

    service.agent = RelateResearchAgent(service.store, chat=fake_chat, model_name="test-model")
    monkeypatch.setattr(api, "service", service)
    client = TestClient(api.app)

    suggested = client.post("/api/connections/suggest")
    item = suggested.json()["ai_suggested"][0]
    reviewed = client.post(f"/api/connections/{item['id']}/review", json={"status": "dismissed"})

    assert suggested.status_code == 200
    assert item["method"] == "bounded_graph_llm_v1"
    assert item["evidence_ids"] == list(suggested_pair)
    assert reviewed.status_code == 200
    assert client.get("/api/connections").json()["ai_suggested"][0]["review_status"] == "dismissed"
    assert any(
        edge.get("origin") == "ai_suggested" for edge in client.get("/api/graph").json()["edges"]
    )


def test_local_agent_selects_tools_for_platform_reported_ad_records(
    tmp_path: Path, monkeypatch
) -> None:
    service = InstagramService(tmp_path / "local-store")

    def fake_chat(messages, _tools):
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        if not tool_messages:
            question = messages[-1]["content"].casefold()
            tool = "get_advertisers" if "advertiser" in question else "get_ad_categories"
            return {"content": "", "tool_calls": [{"function": {"name": tool, "arguments": {}}}]}
        return {"content": "The imported export contains the requested platform-reported records."}

    service.agent = RelateResearchAgent(service.store, chat=fake_chat, model_name="test-model")
    monkeypatch.setattr(api, "service", service)
    client = TestClient(api.app)

    for filename in (
        "advertisers_using_your_activity_or_information.json",
        "other_categories_used_to_reach_you.json",
    ):
        response = client.post(
            "/api/import",
            params={"filename": filename},
            content=(FIXTURES / filename).read_bytes(),
        )
        assert response.status_code == 200

    ad_profile = client.get("/api/overview").json()["ad_profile"]
    advertisers = client.post("/api/ask", json={"question": "Which advertisers appear?"})
    categories = client.post("/api/ask", json={"question": "What ad interest categories?"})

    assert {item["kind"] for item in ad_profile} == {"advertiser", "ad_category"}
    assert advertisers.json()["evidence_class"] == "platform_reported"
    assert len(advertisers.json()["evidence"]) == 3
    assert categories.json()["evidence_class"] == "platform_reported"
    assert len(categories.json()["evidence"]) == 4


def test_api_rejects_unsupported_inputs_without_echoing_content() -> None:
    client = TestClient(api.app)
    response = client.post(
        "/api/import",
        params={"filename": "messages.json"},
        content=b"invented sensitive-looking value",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "unsupported_file"
    assert "invented sensitive-looking value" not in response.text


def test_assistant_options_reports_modes_without_returning_cloud_secrets(monkeypatch) -> None:
    monkeypatch.setattr(api.settings, "cloud_api_key", "must-not-be-returned")
    response = TestClient(api.app).get("/api/assistant-options")

    assert response.status_code == 200
    assert response.json()["modes"] == ["deterministic", "local", "cloud"]
    assert response.json()["cloud_configured"] is True
    assert "must-not-be-returned" not in response.text


def test_ask_rejects_unknown_mode(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))

    response = TestClient(api.app).post(
        "/api/ask", json={"question": "Show my records", "mode": "remote"}
    )

    assert response.status_code == 422


def test_api_forwards_user_key_only_for_cloud_mode_and_never_returns_it(
    tmp_path: Path, monkeypatch
) -> None:
    service = InstagramService(tmp_path / "local-store")
    calls: list[dict[str, object]] = []

    def answer(
        question: str,
        mode: str = "deterministic",
        cloud_api_key=None,
        cloud_model=None,
    ):
        calls.append(
            {
                "question": question,
                "mode": mode,
                "cloud_api_key": cloud_api_key,
                "cloud_model": cloud_model,
            }
        )
        return {"answer": "safe response", "mode": mode}

    monkeypatch.setattr(service, "answer", answer)
    monkeypatch.setattr(api, "service", service)
    secret = "sk-test-sensitive-key"

    response = TestClient(api.app).post(
        "/api/ask",
        json={
            "question": "Which advertisers appear?",
            "mode": "cloud",
            "cloud_api_key": secret,
            "cloud_model": "gpt-4o",
        },
    )

    assert response.status_code == 200
    assert calls == [
        {
            "question": "Which advertisers appear?",
            "mode": "cloud",
            "cloud_api_key": secret,
            "cloud_model": "gpt-4o",
        }
    ]
    assert secret not in response.text


def test_api_does_not_echo_oversized_cloud_key_validation_input() -> None:
    secret = "sk-" + ("x" * 600)

    response = TestClient(api.app).post(
        "/api/ask",
        json={
            "question": "Which advertisers appear?",
            "mode": "cloud",
            "cloud_api_key": secret,
        },
    )

    assert response.status_code == 422
    assert secret not in response.text


def test_api_rejects_malformed_vector_import_without_persisting(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))
    client = TestClient(api.app)
    response = client.post(
        "/api/import",
        params={"filename": "other_categories_used_to_reach_you.json"},
        json={"label_values": [{"label": "Name"}]},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "malformed_vector"
    assert client.get("/api/overview").json()["coverage"]["source_records"] == 0


def test_api_does_not_report_valid_empty_source_as_saved(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))
    response = TestClient(api.app).post(
        "/api/import",
        params={"filename": "other_categories_used_to_reach_you.json"},
        json={"label_values": [{"label": "Name", "vec": []}]},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "no_records_to_import"


def test_question_reports_unavailable_data_honestly(tmp_path: Path, monkeypatch) -> None:
    service = InstagramService(tmp_path / "empty-store")

    def fake_chat(messages, _tools):
        if not any(message.get("role") == "tool" for message in messages):
            return {
                "content": "",
                "tool_calls": [{"function": {"name": "get_saved_post_summary", "arguments": {}}}],
            }
        return {"content": "There are 42 saved posts."}

    service.agent = RelateResearchAgent(service.store, chat=fake_chat)
    monkeypatch.setattr(api, "service", service)
    response = TestClient(api.app).post("/api/ask", json={"question": "How many posts saved?"})

    assert response.status_code == 200
    assert response.json()["evidence_class"] == "unavailable"
    assert "can't determine" in response.json()["answer"]


def test_api_reports_local_ollama_unavailable_without_echoing_question(
    tmp_path: Path, monkeypatch
) -> None:
    service = InstagramService(tmp_path / "local-store")

    def unavailable(
        _question: str,
        mode: str = "deterministic",
        cloud_api_key: str | None = None,
        cloud_model: str | None = None,
    ):
        assert mode == "local"
        assert cloud_api_key is None
        assert cloud_model is None
        raise OllamaUnavailable("ollama_unavailable")

    monkeypatch.setattr(service, "answer", unavailable)
    monkeypatch.setattr(api, "service", service)
    private_question = "private question should not appear in error"
    response = TestClient(api.app).post(
        "/api/ask", json={"question": private_question, "mode": "local"}
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "ollama_unavailable"
    assert private_question not in response.text
