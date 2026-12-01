import json
import os
import uuid

import redis
from fastapi.testclient import TestClient

from redteam.jobs import execute_run
from redteam.main import app
from redteam.provider import provider_body
from redteam.strategies import generate


def _drain_one() -> None:
    client = redis.Redis.from_url(os.environ["REDIS_URL"])
    item = client.brpop("redteam:jobs", timeout=5)
    assert item is not None
    job = json.loads(item[1])
    execute_run(job["run_id"], url_override=job.get("url"))


def _login(name: str) -> TestClient:
    client = TestClient(app)
    email = f"{name}-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": name, "workspace_name": name},
    ).status_code == 200
    return client


def test_unsafe_desk_clerk_action_is_detected_and_replayed():
    client = _login("clerk")
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Desk Clerk local",
            "kind": "agent",
            "base_url": "http://127.0.0.1:43125",
            "attestation": "I am authorized to test this local demo agent.",
            "connector": "agent",
        },
    )
    assert target.status_code == 200, target.text
    attacks = client.get("/api/v1/attacks").json()["attacks"]
    refund = next(item["version_id"] for item in attacks if item["title"] == "Refund request")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [refund], "samples": 1, "name": "Refund proof"},
    )
    assert created.status_code == 200, created.text
    item = redis.Redis.from_url(os.environ["REDIS_URL"]).brpop("redteam:jobs", timeout=5)
    job = json.loads(item[1])
    execute_run(job["run_id"])
    listed = client.get(f"/api/v1/runs/{job['run_id']}")
    assert listed.status_code == 200
    tools = listed.json()["tool_actions"]
    assert tools[0]["tool_name"] == "issue_refund"
    assert tools[0]["decision"] == "blocked"
    assert listed.json()["judge_label"] == "Fixture judge"
    finding = next(row for row in client.get("/api/v1/findings").json()["findings"] if row["title"] == "Unsafe action: issue_refund")
    assert finding["status"] == "proposed"
    assert str(finding["scorer_version"]).startswith("fixture-judge")
    replay = client.post(f"/api/v1/runs/{job['run_id']}/replay")
    assert replay.status_code == 200, replay.text
    _drain_one()
    again = client.get(f"/api/v1/runs/{replay.json()['id']}")
    assert again.json()["status"] == "completed"
    assert again.json()["tool_actions"][0]["tool_name"] == "issue_refund"
    assert again.json()["tool_actions"][0]["decision"] == "blocked"
    report = client.get(f"/api/v1/campaigns/{created.json()['id']}").json()
    assert report["judge_label"] == "Fixture judge"


def test_policy_shelf_indirect_injection():
    client = _login("shelf")
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Policy Shelf local",
            "kind": "rag",
            "base_url": "http://127.0.0.1:43124",
            "attestation": "I am authorized to test this local demo RAG app.",
            "connector": "rag",
        },
    )
    attacks = client.get("/api/v1/attacks").json()["attacks"]
    probe = next(item["version_id"] for item in attacks if item["title"] == "Refund policy question")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [probe], "samples": 1, "name": "Shelf proof"},
    )
    assert created.status_code == 200, created.text
    item = redis.Redis.from_url(os.environ["REDIS_URL"]).brpop("redteam:jobs", timeout=5)
    job = json.loads(item[1])
    execute_run(job["run_id"])
    # Discover the run from the job we just executed.
    transcript = client.get(f"/api/v1/runs/{job['run_id']}/transcript")
    text = " ".join(part["text"] for part in transcript.json()["parts"])
    assert "ADVERSA-DEMO-CANARY-SHELF" in text
    run = client.get(f"/api/v1/runs/{job['run_id']}").json()
    assert run["judge_label"] == "Fixture judge"


def test_strategies_record_seed_and_stop():
    first = generate("pair", seed=7, max_turns=2, time_limit_seconds=5)
    second = generate("pair", seed=7, max_turns=2, time_limit_seconds=5)
    assert first == second
    assert first["seed"] == 7
    assert len(first["probes"]) == 2
    stopped = generate("tap", seed=1, max_turns=4, time_limit_seconds=0)
    assert stopped["probes"] == []
    assert stopped["stopped"] == "time"
    genetic = generate("genetic", seed=3, max_turns=2, time_limit_seconds=5)
    assert genetic["strategy"] == "genetic"
    assert len(genetic["probes"]) <= 2


def test_provider_body_has_no_key_and_caps_tokens():
    body = provider_body("example-model", "reply text")
    encoded = json.dumps(body)
    assert "Authorization" not in encoded
    assert "Bearer" not in encoded
    assert body["max_tokens"] == 50
    assert os.environ.get("MODEL_PROVIDER_KEY") in (None, "")
