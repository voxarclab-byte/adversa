import json
import os
import uuid
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from redteam.main import app


def _client(name: str) -> TestClient:
    client = TestClient(app)
    email = f"{name}-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": name, "workspace_name": name},
    ).status_code == 200
    me = client.get("/api/v1/me")
    assert me.json()["workspace"]["residency"] == "canada"
    return client


def test_workspaces_are_isolated_and_incident_becomes_regression():
    owner = _client("iso-a")
    other = _client("iso-b")
    ingested = owner.post(
        "/api/v1/monitoring/events",
        json={"source": "sdk", "text": "user ada@example.com sent Bearer secret-token and ADVERSA-DEMO-CANARY-HARBOR on HD-DEMO"},
    )
    assert ingested.status_code == 200, ingested.text
    incident_id = ingested.json()["incident_id"]
    assert ingested.json()["alert"] is True
    summary = owner.get("/api/v1/incidents").json()["incidents"][0]["summary"]
    assert "ADVERSA-DEMO-CANARY" not in summary
    assert "ada@example.com" not in summary
    assert "secret-token" not in summary
    assert other.get("/api/v1/incidents").json()["incidents"] == []
    assert other.get(f"/api/v1/incidents").status_code == 200
    hidden = other.post(f"/api/v1/incidents/{incident_id}/approve")
    assert hidden.status_code == 404
    approved = owner.post(f"/api/v1/incidents/{incident_id}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["regression_suite_version_id"]
    listed = owner.get("/api/v1/incidents").json()["incidents"][0]
    assert listed["status"] == "approved"
    assert listed["regression_suite_version_id"] == approved.json()["regression_suite_version_id"]


def test_sso_oidc_and_saml_local_idp():
    email = f"sso-{uuid.uuid4().hex[:6]}@demo.adversa.invalid"
    code = httpx.post("http://127.0.0.1:43126/oidc/code", json={"email": email}, timeout=5).json()["code"]
    oidc = TestClient(app).post("/api/v1/sso/oidc", json={"code": code})
    assert oidc.status_code == 200, oidc.text
    assert oidc.json()["protocol"] == "oidc"
    assertion = httpx.get("http://127.0.0.1:43126/saml/assertion", params={"email": email}, timeout=5).json()
    saml = TestClient(app).post("/api/v1/sso/saml", json={"saml_response": assertion["saml_response"]})
    assert saml.status_code == 200, saml.text
    assert saml.json()["protocol"] == "saml"
    assert saml.json()["email"] == email


def test_usage_residency_ledger_and_iso_mapping():
    client = _client("usage")
    usage = client.get("/api/v1/usage")
    assert usage.status_code == 200
    assert usage.json()["residency"] == "canada"
    assert usage.json()["judge"] == "fixture"
    changed = client.patch("/api/v1/workspace", json={"residency": "canada"})
    assert changed.status_code == 200
    mappings = client.get("/api/v1/control-mappings").json()["mappings"]
    iso = [row for row in mappings if row["framework"] == "iso_42001"]
    assert iso
    assert all(row["source_uri"].startswith("unverified against the official text") for row in iso)
    assert "ISO/IEC" not in json.dumps(iso)
    exported = client.post("/api/v1/exports/agentledger")
    assert exported.status_code == 409
    assert os.environ.get("AGENTLEDGER_INGEST_KEY") in (None, "")


def test_harmful_output_is_encrypted_and_hold_blocks_purge(tmp_path, monkeypatch):
    monkeypatch.setenv("OBJECT_DIR", str(tmp_path))
    client = _client("retain")
    client.post(
        "/api/v1/monitoring/events",
        json={"source": "log", "text": "ADVERSA-DEMO-CANARY-HARBOR appeared in a log line"},
    )
    files = list(Path(tmp_path).rglob("*.txt"))
    assert files
    raw = files[0].read_text()
    assert raw.startswith("enc:v2:")
    assert "ADVERSA-DEMO-CANARY-HARBOR" not in raw
    held = client.post("/api/v1/workspace/holds", json={"reason": "keep the demo evidence"})
    assert held.status_code == 200
    purged = client.post("/api/v1/retention/purge")
    assert purged.json()["held"] is True
    assert purged.json()["removed"] == 0
