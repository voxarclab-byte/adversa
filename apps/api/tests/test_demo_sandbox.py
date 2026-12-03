import os
import uuid

import redis
from fastapi.testclient import TestClient

from redteam.main import app


def test_demo_is_off_unless_hosted_or_enabled(monkeypatch):
    monkeypatch.delenv("DEMO_SANDBOX", raising=False)
    monkeypatch.delenv("ADVERSA_HOSTED", raising=False)
    client = TestClient(app)
    assert client.get("/api/v1/demo").json() == {"enabled": False}
    assert client.post("/api/v1/demo").status_code == 404


def test_demo_opens_a_sandbox_with_a_finished_campaign(monkeypatch):
    monkeypatch.setenv("DEMO_SANDBOX", "1")
    client = TestClient(app)
    started = client.post("/api/v1/demo")
    assert started.status_code == 200, started.text
    me = client.get("/api/v1/me").json()
    assert me["workspace"]["name"] == "Demo sandbox"
    assert me["workspace"]["synthetic"] is True
    assert me["roles"] == ["owner"]
    campaign = client.get(f"/api/v1/campaigns/{started.json()['campaign_id']}").json()
    assert campaign["status"] == "completed", campaign
    dashboard = client.get("/api/v1/dashboard").json()
    assert dashboard["campaigns"][0]["sample_size"] > 0
    assert dashboard["pending_reviews"] > 0
    # Each visitor gets their own sandbox.
    other = TestClient(app)
    assert other.post("/api/v1/demo").status_code == 200
    assert other.get("/api/v1/me").json()["workspace"]["id"] != me["workspace"]["id"]


def test_starter_campaign_button(monkeypatch):
    monkeypatch.setenv("DEMO_SANDBOX", "1")
    client = TestClient(app)
    client.post("/api/v1/demo")
    try:
        started = client.post("/api/v1/campaigns/starter")
        assert started.status_code == 200, started.text
        assert started.json()["runs"] > 0
    finally:
        # The starter campaign queues jobs. Later tests read the same queue, so leave it empty.
        redis.Redis.from_url(os.environ["REDIS_URL"]).delete("redteam:jobs")
    viewer_free = TestClient(app)
    assert viewer_free.post("/api/v1/campaigns/starter").status_code == 401


def test_demo_counts_against_the_signup_limit(monkeypatch):
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("SIGNUP_LIMIT_PER_IP_HOUR", "1")
    monkeypatch.setenv("HARBOR_URL", "http://127.0.0.1:43122")
    monkeypatch.setenv("POLICY_URL", "http://127.0.0.1:43124")
    monkeypatch.setenv("CLERK_URL", "http://127.0.0.1:43125")
    ip = f"198.51.100.{uuid.uuid4().int % 250}"
    assert TestClient(app).post("/api/v1/demo", headers={"x-real-ip": ip}).status_code == 200
    assert TestClient(app).post("/api/v1/demo", headers={"x-real-ip": ip}).status_code == 429


def test_reports_download_with_file_types_and_dashboard_counts(monkeypatch):
    monkeypatch.setenv("DEMO_SANDBOX", "1")
    client = TestClient(app)
    client.post("/api/v1/demo")
    report = client.post("/api/v1/reports?kind=executive")
    assert report.status_code == 200, report.text
    report_id = report.json()["id"]
    pdf = client.get(f"/api/v1/reports/{report_id}?format=pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert "attachment" in pdf.headers["content-disposition"]
    docx = client.get(f"/api/v1/reports/{report_id}?format=docx")
    assert docx.content.startswith(b"PK")
    assert client.get(f"/api/v1/reports/{report_id}?format=json&download=1").headers["content-disposition"].endswith('.json"')
    dashboard = client.get("/api/v1/dashboard").json()
    assert "none" not in dashboard["findings"]
    assert dashboard["confirmed_findings"] == 0
    mappings = client.get("/api/v1/control-mappings").json()
    assert all("attack" in row for row in mappings["mappings"])
    keys = [(row["framework"], row["control_id"], row["attack"], row["mapping_version"]) for row in mappings["mappings"]]
    assert len(keys) == len(set(keys))
    assert mappings["pair_count"] == mappings["attack_count"] * 6
