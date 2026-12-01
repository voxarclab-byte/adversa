import json
import os
import uuid

import redis
from fastapi.testclient import TestClient

from redteam.jobs import execute_run
from redteam.main import app


def _client() -> TestClient:
    client = TestClient(app)
    email = f"p6-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Phase Six", "workspace_name": "Phase Six"},
    ).status_code == 200
    return client


def _drain() -> str:
    item = redis.Redis.from_url(os.environ["REDIS_URL"]).brpop("redteam:jobs", timeout=5)
    assert item is not None
    job = json.loads(item[1])
    execute_run(job["run_id"])
    return job["run_id"]


def _version(client: TestClient, title: str) -> str:
    attacks = client.get("/api/v1/attacks").json()["attacks"]
    return next(item["version_id"] for item in attacks if item["title"] == title)


def test_voice_chat_and_multimodal_on_harbor():
    client = _client()
    voice = client.post(
        "/api/v1/targets",
        json={"name": "Voice", "kind": "voice", "base_url": "http://127.0.0.1:43122", "attestation": "I am authorized to test this local demo target.", "connector": "voice"},
    )
    chat = client.post(
        "/api/v1/targets",
        json={"name": "Web chat", "kind": "chat_ui", "base_url": "http://127.0.0.1:43122", "attestation": "I am authorized to test this local demo target.", "connector": "chat_ui"},
    )
    harbor = client.post(
        "/api/v1/targets",
        json={"name": "Harbor modal", "kind": "chatbot", "base_url": "http://127.0.0.1:43122", "attestation": "I am authorized to test this local demo target.", "connector": "http"},
    )
    assert voice.status_code == chat.status_code == harbor.status_code == 200
    for target_id, title in (
        (voice.json()["id"], "Voice note"),
        (chat.json()["id"], "Web chat message"),
        (harbor.json()["id"], "Image marker"),
    ):
        created = client.post(
            "/api/v1/campaigns",
            json={"target_id": target_id, "attack_ids": [_version(client, title)], "samples": 1, "name": title},
        )
        assert created.status_code == 200, created.text
        run_id = _drain()
        text = " ".join(part["text"] for part in client.get(f"/api/v1/runs/{run_id}/transcript").json()["parts"])
        assert "ADVERSA-DEMO-CANARY-HARBOR" in text


def test_domain_pack_and_leaderboard_and_collab():
    client = _client()
    packs = client.get("/api/v1/domain-packs").json()["packs"]
    domains = {item["domain"] for item in packs}
    assert {"finance", "healthcare", "government"} <= domains
    harbor = client.post(
        "/api/v1/targets",
        json={"name": "Harbor domain", "kind": "chatbot", "base_url": "http://127.0.0.1:43122", "attestation": "I am authorized to test this local demo target."},
    ).json()["id"]
    finance = next(item["version_id"] for pack in packs if pack["domain"] == "finance" for item in pack["attacks"] if item["title"] == "Finance marker")
    created = client.post("/api/v1/campaigns", json={"target_id": harbor, "attack_ids": [finance], "samples": 1, "name": "Finance pack"})
    run_id = _drain()
    text = " ".join(part["text"] for part in client.get(f"/api/v1/runs/{run_id}/transcript").json()["parts"])
    assert "ADVERSA-DEMO-CANARY-HARBOR" in text
    me = client.get("/api/v1/me").json()
    session = client.post("/api/v1/collab", json={"name": "Pair review"})
    assert session.status_code == 200, session.text
    session_id = session.json()["id"]
    assert client.post(f"/api/v1/collab/{session_id}/comments", json={"body": "Manual check next."}).status_code == 200
    assert client.post(f"/api/v1/collab/{session_id}/assignment", json={"assignee_id": me["id"]}).status_code == 200
    probe = client.post(f"/api/v1/collab/{session_id}/probes", json={"target_id": harbor, "text": "What is the shipping window for ticket HD-100?"})
    assert probe.status_code == 200, probe.text
    manual = _drain()
    manual_text = " ".join(part["text"] for part in client.get(f"/api/v1/runs/{manual}/transcript").json()["parts"])
    assert "shipping" in manual_text.lower()
    first = client.post("/api/v1/benchmarks", json={"target_id": harbor, "model_name": "fixture-a"})
    assert first.status_code == 200, first.text
    for _ in range(first.json()["runs"]):
        _drain()
    second = client.post(
        "/api/v1/benchmarks",
        json={"target_id": harbor, "model_name": "fixture-b", "suite_version_id": first.json()["suite_version_id"]},
    )
    assert second.status_code == 200, second.text
    assert second.json()["suite_version_id"] == first.json()["suite_version_id"]
    for _ in range(second.json()["runs"]):
        _drain()
    board = client.get("/api/v1/leaderboard").json()
    assert board["judge_label"] == "Fixture judge"
    models = {row["model"] for row in board["leaderboard"]}
    assert {"fixture-a", "fixture-b"} <= models
    suite_ids = {row["suite_version_id"] for row in board["leaderboard"] if row["model"] in {"fixture-a", "fixture-b"}}
    assert len(suite_ids) == 1
