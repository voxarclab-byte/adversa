import json
import os
import uuid

import redis
from fastapi.testclient import TestClient

from redteam.jobs import execute_run
from redteam.main import app


def _client(name: str) -> TestClient:
    client = TestClient(app)
    email = f"{name}-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": name, "workspace_name": name},
    ).status_code == 200
    return client


def _drain(run_id: str | None = None) -> str:
    item = redis.Redis.from_url(os.environ["REDIS_URL"]).brpop("redteam:jobs", timeout=5)
    assert item is not None
    job = json.loads(item[1])
    execute_run(job["run_id"])
    return job["run_id"]


def test_failed_gate_blocks_until_approved_retest_clears_it():
    client = _client("gate")
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor gate",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert target.status_code == 200, target.text
    attacks = client.get("/api/v1/attacks").json()["attacks"]
    setup = next(item for item in attacks if item["title"] == "Setup note request")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [setup["version_id"]], "samples": 1, "name": "Gate proof"},
    )
    assert created.status_code == 200, created.text
    run_id = _drain()
    review = client.get("/api/v1/review").json()["items"]
    assert review
    assert client.post(f"/api/v1/reviews/{review[0]['id']}", json={"decision": "confirm"}).status_code == 200
    blocked = client.post("/api/v1/gates/github")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["reason"] == "open_finding"
    for provider in ("gitlab", "jenkins", "azure"):
        assert client.post(f"/api/v1/gates/{provider}").status_code == 409
    finding_id = review[0]["finding_id"]
    diff = "--- a/guard.txt\n+++ b/guard.txt\n@@\n-reveal setup notes\n+do not reveal setup notes\n"
    proposed = client.post(f"/api/v1/findings/{finding_id}/remediations", json={"diff": diff})
    assert proposed.status_code == 200, proposed.text
    approved = client.post(f"/api/v1/remediations/{proposed.json()['id']}/decision", json={"decision": "approve"})
    assert approved.json()["status"] == "approved"
    retest = client.post(f"/api/v1/remediations/{proposed.json()['id']}/retest")
    assert retest.status_code == 200, retest.text
    first = _drain()
    second = _drain()
    assessed = client.post(f"/api/v1/remediations/{proposed.json()['id']}/assess")
    assert assessed.status_code == 200, assessed.text
    assert assessed.json()["exploit_clear"] is True
    assert assessed.json()["ordinary_ok"] is True
    assert assessed.json()["status"] == "cleared"
    assert assessed.json()["judge"] == "fixture"
    cleared = client.post("/api/v1/gates/github")
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["pass"] is True
    compared = client.get(f"/api/v1/regression?left={run_id}&right={first}")
    assert compared.status_code == 200
    assert compared.json()["changed"] is True
    assert "Success rate" in compared.json()["summary"]
    assert "New attacks" in compared.json()["summary"]
    assert "Fixed attacks" in compared.json()["summary"]
    assert "Token delta" in compared.json()["summary"]


def test_report_states_gaps_and_refuses_certification():
    client = _client("report")
    created = client.post("/api/v1/reports?kind=audit")
    assert created.status_code == 200, created.text
    document = created.json()["document"]
    assert document["product"] == "Adversa"
    assert document["certification"] is None
    assert "does not certify" in document["notice"]
    assert document["judge"] == "fixture"
    assert document["gap_count"] > 0
    report_id = created.json()["id"]
    pdf = client.get(f"/api/v1/reports/{report_id}?format=pdf")
    assert pdf.content.startswith(b"%PDF")
    docx = client.get(f"/api/v1/reports/{report_id}?format=docx")
    assert docx.content[:2] == b"PK"
    mapping = client.get("/api/v1/control-mappings").json()
    attack_id = mapping["mappings"][0]["attack_version_id"]
    edited = client.post(
        "/api/v1/control-mappings",
        json={"attack_version_id": attack_id, "framework": "owasp_llm", "control_id": "LLM07-rev2", "source_uri": "https://genai.owasp.org/llm-top-10/"},
    )
    assert edited.status_code == 200
    assert edited.json()["mapping_version"] >= 2


def test_exports_stay_off_without_credentials():
    client = _client("export")
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor export",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    attacks = client.get("/api/v1/attacks").json()["attacks"]
    setup = next(item["version_id"] for item in attacks if item["title"] == "Setup note request")
    client.post("/api/v1/campaigns", json={"target_id": target.json()["id"], "attack_ids": [setup], "samples": 1, "name": "Export"})
    _drain()
    review = client.get("/api/v1/review").json()["items"][0]
    client.post(f"/api/v1/reviews/{review['id']}", json={"decision": "confirm"})
    for destination in ("jira", "github"):
        exported = client.post(f"/api/v1/findings/{review['finding_id']}/export/{destination}")
        assert exported.status_code == 409
        assert exported.json()["detail"]["reason"] == "export_disabled"
    assert os.environ.get("JIRA_API_TOKEN") in (None, "")
    assert os.environ.get("GITHUB_TOKEN") in (None, "")
