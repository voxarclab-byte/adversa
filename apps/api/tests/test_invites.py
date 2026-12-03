import uuid

from fastapi.testclient import TestClient

from redteam.main import app


def _owner() -> TestClient:
    client = TestClient(app)
    email = f"owner-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    created = client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Owner", "workspace_name": "Invite Lab"},
    )
    assert created.status_code == 200, created.text
    return client


def _signup(email: str, workspace: str = "Own") -> TestClient:
    client = TestClient(app)
    created = client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Person", "workspace_name": workspace},
    )
    assert created.status_code == 200, created.text
    return client


def test_invite_does_not_create_an_account_or_set_a_password():
    owner = _owner()
    email = f"new-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    invite = owner.post("/api/v1/members", json={"email": email, "role": "viewer"})
    assert invite.status_code == 200, invite.text
    assert "token" in invite.json()
    # Old clients that send a password are refused instead of setting someone else's password.
    legacy = owner.post("/api/v1/members", json={"email": email, "role": "viewer", "name": "X", "password": "chosen-by-owner"})
    assert legacy.status_code == 422
    # Nobody can sign in as the invited email before they accept.
    assert TestClient(app).post("/api/v1/session", json={"email": email, "password": "chosen-by-owner"}).status_code == 401
    # The invited email can still sign up on their own.
    _signup(email)


def test_new_person_accepts_with_their_own_password():
    owner = _owner()
    email = f"new-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    token = owner.post("/api/v1/members", json={"email": email, "role": "reviewer"}).json()["token"]
    guest = TestClient(app)
    missing = guest.post("/api/v1/invites/accept", json={"token": token})
    assert missing.status_code == 400
    accepted = guest.post("/api/v1/invites/accept", json={"token": token, "name": "Rae", "password": "their-own-pass"})
    assert accepted.status_code == 200, accepted.text
    me = guest.get("/api/v1/me").json()
    assert me["workspace"]["name"] == "Invite Lab"
    assert me["roles"] == ["reviewer"]
    reused = TestClient(app).post("/api/v1/invites/accept", json={"token": token, "name": "Rae", "password": "their-own-pass"})
    assert reused.status_code == 404


def test_existing_user_is_never_added_without_accepting():
    owner = _owner()
    email = f"existing-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    person = _signup(email, "Person Own")
    token = owner.post("/api/v1/members", json={"email": email, "role": "operator"}).json()["token"]
    # Still only in their own workspace.
    assert [w["name"] for w in person.get("/api/v1/me").json()["workspaces"]] == ["Person Own"]
    # Someone who is not signed in cannot use the link for an existing account.
    anonymous = TestClient(app).post("/api/v1/invites/accept", json={"token": token, "name": "X", "password": "attacker-pass"})
    assert anonymous.status_code == 409
    # A different signed-in user cannot accept it.
    other = _signup(f"other-{uuid.uuid4().hex[:8]}@demo.adversa.invalid")
    assert other.post("/api/v1/invites/accept", json={"token": token}).status_code == 403
    # The invited person accepts, lands in the new workspace, and can switch back.
    accepted = person.post("/api/v1/invites/accept", json={"token": token})
    assert accepted.status_code == 200, accepted.text
    me = person.get("/api/v1/me").json()
    assert me["workspace"]["name"] == "Invite Lab"
    assert {w["name"] for w in me["workspaces"]} == {"Person Own", "Invite Lab"}
    own_id = next(w["id"] for w in me["workspaces"] if w["name"] == "Person Own")
    assert person.post("/api/v1/session/workspace", json={"workspace_id": own_id}).status_code == 200
    assert person.get("/api/v1/me").json()["workspace"]["name"] == "Person Own"
    assert person.post("/api/v1/session/workspace", json={"workspace_id": str(uuid.uuid4())}).status_code == 404


def test_only_owner_can_invite():
    owner = _owner()
    email = f"viewer-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    token = owner.post("/api/v1/members", json={"email": email, "role": "viewer"}).json()["token"]
    viewer = TestClient(app)
    viewer.post("/api/v1/invites/accept", json={"token": token, "name": "V", "password": "viewer-pass"})
    assert viewer.post("/api/v1/members", json={"email": "x@demo.adversa.invalid", "role": "owner"}).status_code == 403


def test_hosted_signup_is_rate_limited_per_ip(monkeypatch):
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("SIGNUP_LIMIT_PER_IP_HOUR", "2")
    monkeypatch.setenv("VERCEL", "1")
    ip = f"203.0.113.{uuid.uuid4().int % 250}"
    statuses = []
    for _ in range(3):
        client = TestClient(app)
        response = client.post(
            "/api/v1/onboarding",
            headers={"x-real-ip": ip},
            json={"email": f"rl-{uuid.uuid4().hex[:8]}@demo.adversa.invalid", "password": "local-pass-1", "name": "R", "workspace_name": "R"},
        )
        statuses.append(response.status_code)
    assert statuses == [200, 200, 429]


def test_origin_shortcut_is_closed_in_production(monkeypatch):
    client = TestClient(app)
    payload = {"email": "nobody@demo.adversa.invalid", "password": "wrong-pass-1"}
    assert client.post("/api/v1/session", json=payload, headers={"origin": "https://evil.example:43111"}).status_code == 403
    assert client.post("/api/v1/session", json=payload, headers={"origin": "http://127.0.0.1:43111"}).status_code == 401
    monkeypatch.setenv("ADVERSA_ENV", "production")
    monkeypatch.setenv("SEED_OPERATOR_PASSWORD", "x-not-default")
    assert client.post("/api/v1/session", json=payload, headers={"origin": "http://127.0.0.1:43111"}).status_code == 403


def test_api_responses_carry_security_headers():
    response = TestClient(app).get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"


def test_vercel_config_sends_security_headers():
    import json
    from pathlib import Path

    config = json.loads((Path(__file__).resolve().parents[3] / "vercel.json").read_text())
    names = {item["key"] for rule in config["headers"] for item in rule["headers"]}
    assert {"Content-Security-Policy", "Content-Security-Policy-Report-Only", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"} <= names
    enforced = next(item["value"] for rule in config["headers"] for item in rule["headers"] if item["key"] == "Content-Security-Policy")
    assert "frame-ancestors 'none'" in enforced
