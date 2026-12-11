"""Local API tests use invented fixture data and a temporary Relate store."""

from pathlib import Path

from fastapi.testclient import TestClient

import opentrace.api as api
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
    assert preview.json()["records_ready"] == 2
    assert preview.json()["evidence_classes"] == ["observed_activity"]
    assert imported.status_code == 200
    assert imported.json()["records_processed"] == 2
    assert repeated.json()["coverage"]["saved_posts"] == 2

    overview = client.get("/api/overview").json()
    graph = client.get("/api/graph").json()
    saved = next(node for node in graph["nodes"] if node["kind"] == "SavedItem")
    evidence = client.get(f"/api/evidence/{saved['id']}")

    assert overview["insights"][0]["count"] == 2
    assert any(edge["label"] == "SUPPORTED_BY" for edge in graph["edges"])
    assert evidence.status_code == 200
    assert evidence.json()["source_file"] == "saved_posts.json"


def test_platform_reported_ad_records_and_deterministic_question_tools(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "local-store"))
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
    assert len(advertisers.json()["evidence"]) == 2
    assert categories.json()["evidence_class"] == "platform_reported"
    assert len(categories.json()["evidence"]) == 2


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
    monkeypatch.setattr(api, "service", InstagramService(tmp_path / "empty-store"))
    response = TestClient(api.app).post("/api/ask", json={"question": "How many posts saved?"})

    assert response.status_code == 200
    assert response.json()["evidence_class"] == "unavailable"
    assert "can't determine" in response.json()["answer"]
