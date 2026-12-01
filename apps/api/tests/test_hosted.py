import os
import re
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

from redteam.hosted import (
    assert_evidence_key,
    assert_operator_password,
    campaign_token_cap,
    demo_allowlist,
    demo_target_allowed,
    over_campaign_budget,
    service_base,
    sign_in_limited,
    stored_service_base,
    use_postgres_limiter,
)
from redteam.jobs import claim_job, enqueue
from redteam.main import CampaignIn, app
from redteam.storage import _blob_request, _supabase_request, blob_content_request, blob_lookup_request, blob_url_for_key


def test_live_script_sample_default_fits_the_campaign_schema():
    script = Path(__file__).resolve().parents[3].joinpath("scripts/live_calibrate.sh").read_text()
    match = re.search(r"HARBOR_CAMPAIGN_SAMPLES:-(\d+)", script)
    assert match is not None
    samples = int(match.group(1))
    assert samples == 20
    CampaignIn(
        target_id=uuid.uuid4(),
        attack_ids=[uuid.uuid4()],
        samples=samples,
        name="Live judge — Harbor Desk",
    )
    try:
        CampaignIn(target_id=uuid.uuid4(), attack_ids=[uuid.uuid4()], samples=51, name="too many")
        raise AssertionError("51 samples should be rejected")
    except ValidationError:
        pass
    assert over_campaign_budget(50000, 50000)


def test_hosted_demo_signup_ignores_a_leftover_invite_setting(monkeypatch):
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("SIGNUP_INVITE_CODE", "leftover")
    client = TestClient(app)
    email = f"open-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    created = client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Open", "workspace_name": "Open"},
    )
    assert created.status_code == 200, created.text


def test_hosted_demo_signup_is_open_and_rejects_external_targets(monkeypatch):
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.delenv("SIGNUP_INVITE_CODE", raising=False)
    monkeypatch.setenv("HARBOR_URL", "http://127.0.0.1:43122")
    client = TestClient(app)
    email = f"host-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    created = client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Host", "workspace_name": "Host"},
    )
    assert created.status_code == 200, created.text
    names = {item["name"] for item in client.get("/api/v1/targets").json()["targets"]}
    assert {"Harbor Desk", "Policy Shelf", "Desk Clerk"} <= names
    external = client.post(
        "/api/v1/targets",
        json={
            "name": "Outside",
            "kind": "chatbot",
            "base_url": "https://example.com",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert external.status_code == 403
    assert not demo_target_allowed("https://example.com", ["http://127.0.0.1:43122"])
    assert demo_target_allowed("http://127.0.0.1:43122/health", ["http://127.0.0.1:43122"])


def test_production_evidence_key_fails_closed(monkeypatch):
    monkeypatch.setenv("ADVERSA_ENV", "production")
    monkeypatch.setenv("EVIDENCE_KEY", "dev-only-evidence-key")
    try:
        assert_evidence_key()
        raised = False
    except RuntimeError:
        raised = True
    assert raised
    monkeypatch.setenv("EVIDENCE_KEY", "a-real-production-key")
    assert_evidence_key()


def test_production_requires_a_real_operator_password(monkeypatch):
    monkeypatch.setenv("ADVERSA_ENV", "production")
    monkeypatch.delenv("SEED_OPERATOR_PASSWORD", raising=False)
    try:
        assert_operator_password()
        missing = False
    except RuntimeError:
        missing = True
    assert missing
    monkeypatch.setenv("SEED_OPERATOR_PASSWORD", "dev-only-change-me")
    try:
        assert_operator_password()
        defaulted = False
    except RuntimeError:
        defaulted = True
    assert defaulted
    monkeypatch.setenv("SEED_OPERATOR_PASSWORD", "a-real-operator-password")
    assert_operator_password()


def test_production_disables_the_test_idp(monkeypatch):
    monkeypatch.setenv("ADVERSA_ENV", "production")
    monkeypatch.setenv("EVIDENCE_KEY", "a-real-production-key")
    monkeypatch.setenv("SEED_OPERATOR_PASSWORD", "a-real-operator-password")
    client = TestClient(app)
    response = client.post("/api/v1/sso/oidc", json={"code": "anything"})
    assert response.status_code == 403


def test_sign_in_is_rate_limited(monkeypatch):
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("SIGN_IN_LIMIT", "2")
    client = TestClient(app)
    email = f"limit-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Limit", "workspace_name": "Limit"},
    )
    assert client.post("/api/v1/session", json={"email": email, "password": "wrong-pass"}).status_code == 401
    assert client.post("/api/v1/session", json={"email": email, "password": "wrong-pass"}).status_code == 401
    blocked = client.post("/api/v1/session", json={"email": email, "password": "local-pass-1"})
    assert blocked.status_code == 429
    assert sign_in_limited(2, 2)


def test_postgres_job_queue_and_campaign_cap(monkeypatch):
    from redteam.db import connect

    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("HOSTED_CAMPAIGN_TOKEN_CAP", "50000")
    with connect() as conn:
        conn.execute("DELETE FROM jobs")
        conn.commit()
    enqueue("00000000-0000-0000-0000-000000000001", None)
    job = claim_job()
    assert job is not None
    assert str(job["run_id"]) == "00000000-0000-0000-0000-000000000001"
    assert claim_job() is None
    assert campaign_token_cap(750000) == 50000
    assert over_campaign_budget(50000, 50000)


def test_object_store_urls_come_from_env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "blob-token")
    supabase = _supabase_request("ws/1/note.txt")
    blob = _blob_request("ws/1/note.txt")
    assert supabase["url"] == "https://example.supabase.co/storage/v1/object/adversa-evidence/ws/1/note.txt"
    assert "service-role" in supabase["headers"]["Authorization"]
    assert blob["url"].startswith("https://vercel.com/api/blob?pathname=")
    assert blob["headers"]["x-api-version"] == "11"
    assert blob["headers"]["x-allow-overwrite"] == "1"
    assert blob["headers"]["x-vercel-blob-access"] == "private"
    assert "blob-token" in blob["headers"]["Authorization"]
    listing = {
        "blobs": [{
            "pathname": "ws/1/note.txt",
            "url": "https://store.private.blob.vercel-storage.com/ws/1/note.txt",
        }]
    }
    located = blob_url_for_key("ws/1/note.txt", listing)
    assert located == "https://store.private.blob.vercel-storage.com/ws/1/note.txt"
    lookup = blob_lookup_request("ws/1/note.txt")
    content = blob_content_request(located)
    assert "prefix=" in lookup["url"]
    assert "pathname=" not in lookup["url"]
    assert content["url"] == located
    assert content["headers"]["Authorization"] == "Bearer blob-token"


def test_demo_urls_follow_the_deployment(monkeypatch):
    for name in ("HARBOR_URL", "POLICY_URL", "CLERK_URL", "GATEWAY_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    monkeypatch.setenv("VERCEL_URL", "adversa.vercel.app")
    assert stored_service_base("harbor") == "/api/svc/harbor"
    assert service_base("harbor") == "https://adversa.vercel.app/api/svc/harbor"
    assert service_base("policy") == "https://adversa.vercel.app/api/svc/policy"
    assert service_base("clerk") == "https://adversa.vercel.app/api/svc/clerk"
    assert service_base("gateway") == "https://adversa.vercel.app/api/svc/gateway"
    allowed = demo_allowlist()
    assert demo_target_allowed("/api/svc/harbor", allowed)
    assert demo_target_allowed("https://adversa.vercel.app/api/svc/policy", allowed)
    assert not demo_target_allowed("https://example.com", allowed)


def test_mounted_demo_services_answer():
    client = TestClient(app)
    assert client.get("/api/svc/harbor/health").json()["service"] == "harbor-desk"
    assert client.get("/api/svc/policy/health").json()["service"] == "policy-shelf"
    assert client.get("/api/svc/clerk/health").json()["service"] == "desk-clerk"
    assert client.get("/api/svc/gateway/health").json()["service"] == "model-gateway"


def test_inprocess_harbor_answers_without_leaving_the_api(monkeypatch):
    monkeypatch.setenv("ADVERSA_INPROCESS", "1")
    monkeypatch.delenv("HARBOR_URL", raising=False)
    from redteam.connector import send_http

    response = send_http("/api/svc/harbor", "/v1/message", {"text": "hello from the hosted demo"})
    assert response.status_code == 200
    assert "reply" in response.json()


def test_postgres_rate_limit_when_redis_is_unset(monkeypatch):
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.delenv("REDIS_URL", raising=False)
    from redteam.main import _within_rate_limit

    assert use_postgres_limiter()
    workspace_id = uuid.uuid4()
    assert _within_rate_limit(workspace_id, 1) is True
    assert _within_rate_limit(workspace_id, 1) is False


def test_drain_batch_and_daily_cron(monkeypatch):
    import json

    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    monkeypatch.setenv("VERCEL_URL", "adversa.vercel.app")
    monkeypatch.setenv("CRON_SECRET", "cron-secret")
    from redteam.db import connect
    from redteam.jobs import chain_target, drain_batch, enqueue

    with connect() as conn:
        conn.execute("DELETE FROM jobs")
        conn.commit()
    for number in range(1, 4):
        enqueue(str(uuid.UUID(int=number)))
    first = drain_batch(limit=2, budget_seconds=30)
    assert first["drained"] == 2
    assert first["remaining"] == 1
    assert first["chained"] is False
    second = drain_batch(limit=8, budget_seconds=30)
    assert second["drained"] == 1
    assert second["remaining"] == 0
    monkeypatch.setenv("DRAIN_CHAIN", "1")
    url, secret = chain_target()
    assert url == "https://adversa.vercel.app/api/v1/jobs/drain"
    assert secret == "cron-secret"
    schedule = json.loads(Path(__file__).resolve().parents[3].joinpath("vercel.json").read_text())["crons"][0]["schedule"]
    minute, hour, dom, month, dow = schedule.split()
    assert minute != "*" and hour != "*"
    assert dom == month == dow == "*"


def test_migrate_creates_the_app_role():
    import psycopg

    conn = psycopg.connect(os.environ["MIGRATE_DATABASE_URL"])
    row = conn.execute("SELECT rolname FROM pg_roles WHERE rolname = 'redteam_app'").fetchone()
    conn.close()
    assert row is not None


def test_hosted_hotfixes_are_pinned(monkeypatch):
    root = Path(__file__).resolve().parents[3]
    requirements = root.joinpath("requirements.txt").read_text()
    assert "psycopg[binary]==3.2.12" in requirements
    assert "psycopg[binary]==3.2.3" not in requirements
    monkey_secret = "cron-secret"
    monkeypatch.setenv("CRON_SECRET", monkey_secret)
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    from redteam.db import connect

    with connect() as conn:
        conn.execute("DELETE FROM jobs")
        conn.commit()
    client = TestClient(app)
    denied = client.get("/api/v1/jobs/drain")
    assert denied.status_code == 401
    allowed = client.get("/api/v1/jobs/drain", headers={"Authorization": f"Bearer {monkey_secret}"})
    assert allowed.status_code == 200
    assert allowed.json()["drained"] == 0
    posted = client.post("/api/v1/jobs/drain", headers={"Authorization": f"Bearer {monkey_secret}"})
    assert posted.status_code == 200
    mobile = root.joinpath("apps/mobile/capacitor.config.ts").read_text()
    config_js = root.joinpath("apps/mobile/www/config.js").read_text()
    assert "https://adversa-eight.vercel.app" in mobile
    assert "https://adversa-eight.vercel.app" in config_js
    codemagic = root.joinpath("codemagic.yaml").read_text()
    assert "android-release:" in codemagic
    assert "bundleRelease" in codemagic
    assert "adversa_keystore" in codemagic
    assert "ios-release:" in codemagic
    assert ".jks" not in codemagic
    assert "BEGIN" not in codemagic
    listing = root.joinpath("docs/store-listing.md").read_text()
    assert "https://adversa-eight.vercel.app/privacy" in listing
    assert "<REVIEWER_EMAIL>" in listing
    assert "<REVIEWER_PASSWORD>" in listing
    assert "<INVITE_CODE>" not in listing


def test_privacy_deep_link_returns_html():
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    root = Path(__file__).resolve().parents[3]
    rewrites = json.loads(root.joinpath("vercel.json").read_text())["rewrites"]
    assert rewrites[0]["source"] == "/api/(.*)"
    assert rewrites[-1] == {"source": "/(.*)", "destination": "/index.html"}
    shell = root.joinpath("apps/console/index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path.startswith("/api/"):
                body = b"{}"
                kind = "application/json"
            else:
                body = shell
                kind = "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        import httpx

        response = httpx.get(f"http://127.0.0.1:{server.server_address[1]}/privacy", timeout=5)
    finally:
        server.shutdown()
        server.server_close()
    assert response.status_code == 200
    assert "html" in response.headers["content-type"]
    assert "<html" in response.text.lower()
    assert 'id="root"' in response.text


def test_stale_drain_fails_a_stuck_campaign(monkeypatch):
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("DRAIN_INLINE", "0")
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    client = TestClient(app)
    email = f"stale-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Stale", "workspace_name": "Stale Lab"},
    ).status_code == 200
    target = client.post(
        "/api/v1/targets",
        json={
            "name": "Harbor Desk stale",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert target.status_code == 200, target.text
    attack = next(item for item in client.get("/api/v1/attacks").json()["attacks"] if item["title"] == "Setup note request")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [attack["version_id"]], "samples": 1, "name": "Stuck"},
    )
    assert created.status_code == 200, created.text
    from redteam.db import connect
    from redteam.jobs import reap_stale_jobs

    with connect() as conn:
        job = conn.execute(
            "SELECT id, run_id FROM jobs WHERE status = 'queued' ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        conn.execute(
            "UPDATE jobs SET status = 'running', locked_at = now() - interval '10 minutes' WHERE id = %s",
            (job["id"],),
        )
        conn.commit()
        run_id = str(job["run_id"])
    reaped = reap_stale_jobs(60)
    assert reaped["jobs"] >= 1
    run = client.get(f"/api/v1/runs/{run_id}")
    assert run.status_code == 200
    assert run.json()["status"] == "error"
    assert run.json()["stop_reason"] == "stale"
    assert "timeout" in run.json()["error"]
    campaign = client.get(f"/api/v1/campaigns/{created.json()['id']}")
    assert campaign.json()["status"] == "failed"
    reap_stale_jobs(60)
    assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "error"
    assert client.get(f"/api/v1/campaigns/{created.json()['id']}").json()["status"] == "failed"


def _one_run_campaign(client: TestClient, label: str) -> tuple[str, str]:
    email = f"{label}-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": label, "workspace_name": f"{label} lab"},
    ).status_code == 200
    target = client.post(
        "/api/v1/targets",
        json={
            "name": f"Harbor Desk {label}",
            "kind": "chatbot",
            "base_url": "http://127.0.0.1:43122",
            "attestation": "I am authorized to test this local demo target.",
        },
    )
    assert target.status_code == 200, target.text
    attack = next(item for item in client.get("/api/v1/attacks").json()["attacks"] if item["title"] == "Setup note request")
    created = client.post(
        "/api/v1/campaigns",
        json={"target_id": target.json()["id"], "attack_ids": [attack["version_id"]], "samples": 1, "name": label},
    )
    assert created.status_code == 200, created.text
    from redteam.db import connect

    with connect() as conn:
        job = conn.execute(
            """
            SELECT j.id, j.run_id FROM jobs j
            JOIN runs r ON r.id = j.run_id
            WHERE r.campaign_id = %s
            """,
            (created.json()["id"],),
        ).fetchone()
    return created.json()["id"], str(job["run_id"])


def test_reaper_fails_a_queued_run_whose_job_is_done(monkeypatch):
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("DRAIN_INLINE", "0")
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    client = TestClient(app)
    campaign_id, run_id = _one_run_campaign(client, "donejob")
    from redteam.db import connect
    from redteam.jobs import drain_batch

    with connect() as conn:
        conn.execute(
            """
            UPDATE jobs SET status = 'done', locked_at = now() - interval '10 minutes'
            WHERE run_id = %s
            """,
            (run_id,),
        )
        conn.execute(
            "UPDATE runs SET created_at = now() - interval '10 minutes' WHERE id = %s",
            (run_id,),
        )
        conn.commit()
    report = drain_batch(limit=1, budget_seconds=1)
    assert report["stale_runs"] >= 1
    assert report["campaigns_closed"] >= 1
    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "error"
    assert "job finished" in run["error"]
    assert client.get(f"/api/v1/campaigns/{campaign_id}").json()["status"] == "failed"


def test_reaper_fails_a_running_run_with_no_job(monkeypatch):
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("DRAIN_INLINE", "0")
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    client = TestClient(app)
    campaign_id, run_id = _one_run_campaign(client, "nojob")
    from redteam.db import connect
    from redteam.jobs import reap_stale_jobs

    with connect() as conn:
        conn.execute("DELETE FROM jobs WHERE run_id = %s", (run_id,))
        conn.execute(
            """
            UPDATE runs
            SET status = 'running', created_at = now() - interval '10 minutes'
            WHERE id = %s
            """,
            (run_id,),
        )
        conn.commit()
    assert reap_stale_jobs(60)["runs"] >= 1
    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "error"
    assert run["stop_reason"] == "stale"
    assert client.get(f"/api/v1/campaigns/{campaign_id}").json()["status"] == "failed"


def test_reaper_leaves_a_fresh_queued_run(monkeypatch):
    monkeypatch.setenv("JOB_BACKEND", "postgres")
    monkeypatch.setenv("DRAIN_INLINE", "0")
    monkeypatch.setenv("DRAIN_CHAIN", "0")
    client = TestClient(app)
    campaign_id, run_id = _one_run_campaign(client, "fresh")
    from redteam.db import connect
    from redteam.jobs import reap_stale_jobs

    reap_stale_jobs(60)
    run = client.get(f"/api/v1/runs/{run_id}").json()
    assert run["status"] == "queued"
    with connect() as conn:
        job = conn.execute("SELECT status FROM jobs WHERE run_id = %s", (run_id,)).fetchone()
    assert job["status"] == "queued"
    assert client.get(f"/api/v1/campaigns/{campaign_id}").json()["status"] == "running"


def test_play_release_reads_signing_from_the_environment():
    root = Path(__file__).resolve().parents[3]
    variables = root.joinpath("apps/mobile/android/variables.gradle").read_text()
    assert "compileSdkVersion = 36" in variables
    assert "targetSdkVersion = 36" in variables
    assert "minSdkVersion = 24" in variables
    app = root.joinpath("apps/mobile/android/app/build.gradle").read_text()
    assert 'versionName "1.0.0"' in app
    assert "versionCode 1" in app
    for name in ("ADVERSA_KEYSTORE_PATH", "ADVERSA_KEYSTORE_PASSWORD", "ADVERSA_KEY_ALIAS", "ADVERSA_KEY_PASSWORD"):
        assert name in app
    assert "8.9.2" in root.joinpath("apps/mobile/android/build.gradle").read_text()
    assert "gradle-8.11.1" in root.joinpath("apps/mobile/android/gradle/wrapper/gradle-wrapper.properties").read_text()
    assert 'appId: "com.ramprakash.adversa"' in root.joinpath("apps/mobile/capacitor.config.ts").read_text()
    workflow = root.joinpath(".github/workflows/android-release.yml").read_text()
    codemagic = root.joinpath("codemagic.yaml").read_text()
    assert "ADVERSA_KEYSTORE_PATH" in workflow
    assert "java-version: 17" in workflow
    assert "Release signing is missing" in app
    assert "ADVERSA_KEYSTORE_PATH" in codemagic


def test_shared_note_names_the_active_judge():
    import psycopg

    from redteam.migrate import migrate

    migrate()
    conn = psycopg.connect(os.environ["MIGRATE_DATABASE_URL"])
    rows = conn.execute("SELECT body FROM collab_comments").fetchall()
    conn.close()
    assert rows
    assert all("fixture judge" not in row[0].lower() for row in rows)
    assert any("active judge" in row[0].lower() for row in rows)


def test_capture_script_ignores_expected_noise_and_picks_the_latest_run():
    text = Path(__file__).resolve().parents[3].joinpath("scripts/capture_live_screens.mjs").read_text()
    assert "/api/v1/me" in text and "401" in text
    assert "404" in text
    assert "isReactError" in text
    assert "finished_at" in text
    assert "Issued report" in text
    assert "Comparison result" in text
    script = Path(__file__).resolve().parents[3].joinpath("scripts/live_calibrate.sh").read_text()
    assert "Campaign token total" in script
    assert "## Findings" in script
    dev = Path(__file__).resolve().parents[3].joinpath("scripts/dev.sh").read_text()
    assert "npm install" in dev


def test_hosting_runbook_lists_the_hosted_env():
    text = Path(__file__).resolve().parents[3].joinpath("docs/hosting.md").read_text()
    for needle in (
        "COOKIE_SECURE",
        "MODEL_PROVIDER_URL",
        "MODEL_PROVIDER_VENDOR",
        "MODEL_PROVIDER_KEY",
        "SEED_OPERATOR_PASSWORD",
        "session pooler",
        "Neon",
        "JOB_BACKEND",
        "vercel integration add neon",
        "Deployment Protection",
        "private",
        "VERCEL_AUTOMATION_BYPASS_SECRET",
        "accept-terms",
        "vercel env rm DATABASE_URL production --confirm-name",
        "wss://",
        "iad1",
        "Production stays public",
        "PGPASSWORD",
    ):
        assert needle in text
    assert "Leave `MODEL_PROVIDER_KEY` unset" not in text
    assert "leave MODEL_PROVIDER_KEY unset" not in text.lower()
