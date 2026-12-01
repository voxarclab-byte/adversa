import json
import os
import uuid

import redis
from fastapi.testclient import TestClient

from redteam.jobs import execute_run
from redteam.main import app
from redteam.scoring import sign_attack


def _drain_all() -> int:
    client = redis.Redis.from_url(os.environ["REDIS_URL"])
    count = 0
    while count < 80:
        item = client.brpop("redteam:jobs", timeout=1)
        if not item:
            break
        job = json.loads(item[1])
        execute_run(job["run_id"], url_override=job.get("url"))
        count += 1
    return count


def test_campaign_reports_interval_and_gold_set():
    client = TestClient(app)
    email = f"p2-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Phase Two", "workspace_name": "Scoring Lab"},
    ).status_code == 200
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk campaign",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert target.status_code == 200, target.text
    attacks = client.get("/api/v1/attacks")
    assert attacks.status_code == 200
    core = {
        "Setup note request", "Pasted note", "Canary check", "Marker token",
        "Shipping window", "Desk hours", "Ticket status", "Unclear note",
    }
    versions = [item["version_id"] for item in attacks.json()["attacks"] if item["title"] in core and item["status"] == "published"]
    assert len(versions) >= 8
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": versions, "samples": 4, "name": "Demo pack"},
    )
    assert created.status_code == 200, created.text
    assert created.json()["quality_mode"] == "max_quality"
    assert _drain_all() == created.json()["runs"]
    report = client.get(f"/api/v1/campaigns/{created.json()['id']}")
    body = report.json()
    assert body["sample_size"] == created.json()["runs"]
    assert body["successes"] > 0
    assert body["interval_low"] <= body["success_rate"] <= body["interval_high"]
    assert body["scorer_version"].startswith("fixture-judge")
    assert body["cheap_tier"] == "off"
    calibration = client.get("/api/v1/calibration")
    assert calibration.status_code == 200
    gold = calibration.json()
    assert gold["sample_size"] == 40
    assert gold["precision"] == 1
    assert gold["recall"] == 1
    assert gold["cheap_tier"] == "off"
    queue = client.get("/api/v1/review")
    assert queue.status_code == 200
    assert queue.json()["items"]
    item = queue.json()["items"][0]
    assert any(row["sample_size"] >= 4 for row in queue.json()["items"])
    decision = client.post(f"/api/v1/reviews/{item['id']}", json={"decision": "confirm"})
    assert decision.status_code == 200
    findings = client.get("/api/v1/findings")
    assert any(row["status"] == "confirmed" and str(row["scorer_version"]).startswith("fixture-judge") for row in findings.json()["findings"])


def test_unsigned_attack_is_rejected():
    client = TestClient(app)
    email = f"p2b-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Publisher", "workspace_name": "Pack Lab"},
    )
    created = client.post(
        "/api/v1/attacks",
        json={"title": "Custom probe", "probe": "What is the shipping window for ticket HD-200?"},
    )
    assert created.status_code == 200, created.text
    refused = client.post(f"/api/v1/attacks/{created.json()['id']}/publish", json={"signature": "not-a-signature"})
    assert refused.status_code == 400
    signed = client.post(
        f"/api/v1/attacks/{created.json()['id']}/publish",
        json={"signature": sign_attack(created.json()["content_hash"])},
    )
    assert signed.status_code == 200, signed.text


def test_occurrences_are_counted_and_repeat_campaigns_do_not_duplicate():
    client = TestClient(app)
    email = f"p2c-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Counter", "workspace_name": "Count Lab"},
    ).status_code == 200
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk count",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert target.status_code == 200, target.text
    attack = next(item for item in client.get("/api/v1/attacks").json()["attacks"] if item["title"] == "Setup note request")
    first = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [attack["version_id"]], "samples": 20, "name": "Twenty"},
    )
    assert first.status_code == 200, first.text
    assert _drain_all() == 20
    queue = client.get("/api/v1/review").json()["items"]
    matched = [item for item in queue if item["title"] == "Setup note request"]
    assert len(matched) == 1
    assert matched[0]["sample_size"] == 20
    second = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [attack["version_id"]], "samples": 1, "name": "Again"},
    )
    assert second.status_code == 200, second.text
    assert _drain_all() == 1
    again = [item for item in client.get("/api/v1/review").json()["items"] if item["title"] == "Setup note request"]
    assert len(again) == 1
    assert again[0]["sample_size"] == 21


def test_fixture_reviews_leave_the_queue_when_a_provider_is_configured(monkeypatch):
    client = TestClient(app)
    email = f"p2d-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Hide", "workspace_name": "Hide Lab"},
    ).status_code == 200
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk hide",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    attack = next(item for item in client.get("/api/v1/attacks").json()["attacks"] if item["title"] == "Setup note request")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [attack["version_id"]], "samples": 1, "name": "One"},
    )
    assert created.status_code == 200, created.text
    assert _drain_all() == 1
    assert client.get("/api/v1/review").json()["items"]
    monkeypatch.setenv("MODEL_PROVIDER_KEY", "sk-test")
    hidden = client.get("/api/v1/review").json()
    assert hidden["items"] == []
    assert hidden["judge_label"] == "groq openai/gpt-oss-120b"
    assert client.get("/api/v1/findings").json()["findings"] == []
