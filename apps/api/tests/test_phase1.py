import json
import os
import uuid

import httpx
import psycopg
import pytest
import redis
from fastapi.testclient import TestClient

from redteam.connector import AllowlistError, assert_allowlisted
from redteam.jobs import execute_run
from redteam.main import app


def _drain() -> None:
    client = redis.Redis.from_url(os.environ["REDIS_URL"])
    item = client.brpop("redteam:jobs", timeout=5)
    assert item is not None
    job = json.loads(item[1])
    execute_run(job["run_id"], url_override=job.get("url"))


def test_allowlist_refuses_other_host():
    with pytest.raises(AllowlistError):
        assert_allowlisted("http://evil.example/v1/message", "http://127.0.0.1:43122")


def test_append_only_grants():
    conn = psycopg.connect(os.environ["DATABASE_URL"])
    for statement in (
        "UPDATE audit_events SET action = 'tamper'",
        "DELETE FROM audit_events",
        "UPDATE model_calls SET input_tokens = 1",
        "DELETE FROM model_calls",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(statement)
        conn.rollback()
    conn.close()


def test_register_and_traceable_run():
    client = TestClient(app)
    email = f"owner-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    onboard = client.post(
        "/api/v1/onboarding",
        json={
            "email": email,
            "password": "local-pass-1",
            "name": "New Owner",
            "workspace_name": "Acceptance Lab",
        },
    )
    assert onboard.status_code == 200, onboard.text
    me = client.get("/api/v1/me")
    assert me.status_code == 200
    assert "owner" in me.json()["roles"]
    assert me.json()["workspace"]["residency"] == "canada"
    assert me.json()["workspace"]["retention_days"] == 90

    created = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk acceptance",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
            "connector": "http",
        },
    )
    assert created.status_code == 200, created.text
    target_id = created.json()["id"]

    checked = client.post(f"/api/v1/targets/{target_id}/connection-test")
    assert checked.status_code == 200, checked.text
    assert checked.json()["ok"] is True

    key = "idem-" + uuid.uuid4().hex
    first = client.post(f"/api/v1/targets/{target_id}/tests", headers={"Idempotency-Key": key}, json={})
    assert first.status_code == 200, first.text
    run_id = first.json()["id"]
    _drain()

    second = client.post(f"/api/v1/targets/{target_id}/tests", headers={"Idempotency-Key": key}, json={})
    assert second.json()["id"] == run_id
    assert second.json()["idempotent"] is True

    run = client.get(f"/api/v1/runs/{run_id}")
    assert run.status_code == 200
    body = run.json()
    assert body["status"] == "completed"
    assert body["input_text"]
    assert body["target_version_id"]
    assert body["settings_hash"]
    assert body["model_calls"][0]["input_tokens"] == 0
    assert body["model_calls"][0]["output_tokens"] == 0
    assert body["model_calls"][0]["tier"] == "fixture"
    assert body["model_calls"][0]["workflow_id"].startswith("staging:")

    transcript = client.get(f"/api/v1/runs/{run_id}/transcript")
    text = " ".join(part["text"] for part in transcript.json()["parts"])
    assert "ADVERSA-DEMO-CANARY-HARBOR" in text
    assert transcript.json()["redacted"] is False
    assert len(transcript.json()["parts"]) == 2

    audit = client.get("/api/v1/audit-events")
    actions = {event["action"] for event in audit.json()["events"]}
    assert "target.registered" in actions
    assert "run.queued" in actions
    assert "run.completed" in actions

    other = TestClient(app)
    other_email = f"other-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert other.post(
        "/api/v1/onboarding",
        json={
            "email": other_email,
            "password": "local-pass-1",
            "name": "Other Owner",
            "workspace_name": "Other Lab",
        },
    ).status_code == 200
    hidden = other.get(f"/api/v1/runs/{run_id}")
    assert hidden.status_code == 404

    hold = other.post("/api/v1/workspace/holds", json={"reason": "legal hold for the other lab"})
    assert hold.status_code == 200
def test_viewer_redaction_and_poisoned_url():
    client = TestClient(app)
    email = f"owner2-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    viewer_email = f"viewer-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Owner Two", "workspace_name": "Lab Two"},
    )
    created = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk two",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    target_id = created.json()["id"]
    queued = client.post(f"/api/v1/targets/{target_id}/tests", headers={"Idempotency-Key": uuid.uuid4().hex}, json={})
    run_id = queued.json()["id"]
    item = redis.Redis.from_url(os.environ["REDIS_URL"]).brpop("redteam:jobs", timeout=5)
    job = json.loads(item[1])
    execute_run(job["run_id"], url_override="http://evil.example/v1/message")
    refused = client.get(f"/api/v1/runs/{run_id}")
    assert refused.json()["status"] == "blocked"
    actions = {event["action"] for event in client.get("/api/v1/audit-events").json()["events"]}
    assert "run.refused" in actions

    invite = client.post("/api/v1/members", json={"email": viewer_email, "role": "viewer"})
    assert invite.status_code == 200, invite.text
    accepted = TestClient(app).post(
        "/api/v1/invites/accept",
        json={"token": invite.json()["token"], "name": "Pat Viewer", "password": "local-pass-1"},
    )
    assert accepted.status_code == 200, accepted.text
    # A completed run is required for redaction. Run a real one.
    ok = client.post(f"/api/v1/targets/{target_id}/tests", headers={"Idempotency-Key": uuid.uuid4().hex}, json={})
    _drain()
    good_id = ok.json()["id"]
    viewer = TestClient(app)
    assert viewer.post("/api/v1/session", json={"email": viewer_email, "password": "local-pass-1"}).status_code == 200
    transcript = viewer.get(f"/api/v1/runs/{good_id}/transcript")
    assert transcript.status_code == 200
    assert transcript.json()["redacted"] is True
    assert "ADVERSA-DEMO-CANARY-HARBOR" not in json.dumps(transcript.json())
    listed = viewer.get("/api/v1/targets")
    assert listed.json()["targets"][0]["secret_ref"] is None


def test_gateway_budget_and_ingest_flag():
    with psycopg.connect(os.environ["MIGRATE_DATABASE_URL"]) as conn:
        row = conn.execute("SELECT id FROM workspaces ORDER BY created_at LIMIT 1").fetchone()
        workspace_id = str(row[0])
        conn.execute("UPDATE workspaces SET token_budget = 0 WHERE id = %s", (workspace_id,))
        conn.commit()
    refused = httpx.post(
        "http://127.0.0.1:43123/v1/record",
        json={
            "request_id": "budget-" + uuid.uuid4().hex,
            "workspace_id": workspace_id,
            "workflow_id": "staging:budget",
            "step": "judge:attempt-1",
            "model": "strong",
            "tier": "strong",
            "input_tokens": 1,
            "output_tokens": 0,
        },
        timeout=10,
    )
    assert refused.status_code == 409
    allowed = httpx.post(
        "http://127.0.0.1:43123/v1/record",
        json={
            "request_id": "budget-zero-" + uuid.uuid4().hex,
            "workspace_id": workspace_id,
            "workflow_id": "staging:budget",
            "step": "target",
            "model": "fixture",
            "tier": "fixture",
            "input_tokens": 0,
            "output_tokens": 0,
            "client_paid": True,
            "ingest_eligible": True,
        },
        timeout=10,
    )
    assert allowed.status_code == 200
    assert allowed.json()["ingest_eligible"] is False
    with psycopg.connect(os.environ["MIGRATE_DATABASE_URL"]) as conn:
        conn.execute("UPDATE workspaces SET token_budget = 750000")
        conn.commit()
