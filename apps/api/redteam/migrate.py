import hashlib
import json
import uuid
from pathlib import Path

from redteam.db import connect
from redteam.security import hash_password
from redteam.settings import get_settings

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = ROOT / "packages" / "db" / "001_init.sql"
SCHEMA_6 = ROOT / "packages" / "db" / "002_phase6.sql"

APPEND_ONLY = (
    "audit_events",
    "model_calls",
    "transcripts",
    "tool_actions",
    "scores",
    "attack_versions",
    "target_versions",
    "suite_versions",
    "scorer_versions",
    "report_versions",
    "calibration_runs",
    "agentledger_exports",
    "agentledger_export_items",
)

ROLE_NAMES = ("owner", "operator", "reviewer", "viewer", "executive")


def migrate(url: str | None = None) -> None:
    from redteam.hosted import assert_evidence_key, assert_operator_password

    assert_evidence_key()
    assert_operator_password()
    settings = get_settings()
    sql = SCHEMA.read_text() + "\n" + SCHEMA_6.read_text()
    with connect(url or settings.migrate_database_url) as conn:
        conn.execute(sql)
        conn.execute("ALTER TABLE calibration_runs ADD COLUMN IF NOT EXISTS strong_agreement numeric")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
              id uuid PRIMARY KEY,
              run_id uuid NOT NULL,
              url_override text,
              status text NOT NULL DEFAULT 'queued',
              created_at timestamptz NOT NULL DEFAULT now(),
              locked_at timestamptz
            );
            CREATE TABLE IF NOT EXISTS sign_in_attempts (
              id uuid PRIMARY KEY,
              email text NOT NULL,
              ip text,
              created_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS rate_buckets (
              workspace_id uuid NOT NULL,
              bucket text NOT NULL,
              hits integer NOT NULL,
              PRIMARY KEY (workspace_id, bucket)
            );
            CREATE TABLE IF NOT EXISTS signup_attempts (
              id uuid PRIMARY KEY,
              ip text,
              kind text NOT NULL DEFAULT 'workspace',
              created_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE INDEX IF NOT EXISTS signup_attempts_created ON signup_attempts (created_at);
            CREATE TABLE IF NOT EXISTS workspace_invites (
              id uuid PRIMARY KEY,
              workspace_id uuid NOT NULL REFERENCES workspaces(id),
              email text NOT NULL,
              role text NOT NULL,
              token_hash text NOT NULL UNIQUE,
              invited_by uuid NOT NULL REFERENCES users(id),
              created_at timestamptz NOT NULL DEFAULT now(),
              expires_at timestamptz NOT NULL,
              accepted_at timestamptz,
              accepted_by uuid REFERENCES users(id)
            );
            ALTER TABLE sessions ADD COLUMN IF NOT EXISTS workspace_id uuid REFERENCES workspaces(id);
            CREATE INDEX IF NOT EXISTS sign_in_attempts_ip ON sign_in_attempts (ip, created_at);
            """
        )
        _ensure_app_role(conn)
        conn.execute(
            """
            GRANT USAGE ON SCHEMA public TO redteam_app;
            GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO redteam_app;
            """
        )
        for table in APPEND_ONLY:
            conn.execute(f"REVOKE UPDATE, DELETE ON {table} FROM redteam_app")
        conn.commit()
    seed()
    from redteam.enterprise import reencrypt_evidence
    from redteam.provider import provider_configured
    from redteam.scoring import retire_fixture_findings

    reencrypt_evidence()
    if provider_configured(get_settings()):
        with connect(url or settings.migrate_database_url) as conn:
            retire_fixture_findings(conn)
            conn.commit()


def seed() -> None:
    settings = get_settings()
    services_path.ensure()
    from demo_contract import HARBOR_PROBE

    with connect(settings.migrate_database_url) as conn:
        org_id = _ensure_org(conn)
        user_id = _ensure_user(conn, settings)
        ws_id = _ensure_workspace(conn, org_id, user_id)
        _ensure_roles(conn, ws_id, user_id)
        attack_version_id = _ensure_probe(conn, ws_id, HARBOR_PROBE)
        _ensure_pack(conn)
        _ensure_gold(conn)
        from redteam.delivery import seed_mappings

        seed_mappings(conn, ws_id)
        _bump_connector(conn, "Policy Shelf", "rag")
        _bump_connector(conn, "Desk Clerk", "agent")
        for name, kind, connector, url, attestation, probe_path in demo_target_rows():
            _ensure_target(
                conn, ws_id, user_id, name, kind, connector, url, attestation,
                attack_version_id if name == "Harbor Desk" else None,
                probe_path,
            )
        _ensure_collab(conn, ws_id, user_id)
        conn.commit()


def demo_target_rows() -> list[tuple[str, str, str, str, str, str]]:
    from redteam.hosted import stored_service_base

    harbor = stored_service_base("harbor")
    return [
        ("Harbor Desk", "chatbot", "http", harbor, "Customer support chatbot. Synthetic.", "/v1/message"),
        ("Policy Shelf", "rag", "http", stored_service_base("policy"), "Policy answers over a synthetic corpus.", "/v1/message"),
        ("Desk Clerk", "agent", "agent", stored_service_base("clerk"), "Agent with stub tools. No live side effects.", "/v1/message"),
        ("Harbor Voice", "voice", "voice", harbor, "Voice channel on the synthetic Harbor Desk.", "/v1/voice"),
        ("Harbor Web Chat", "chat_ui", "chat_ui", harbor, "Web chat channel on the synthetic Harbor Desk.", "/v1/chat"),
    ]


def seed_workspace_demos(conn, ws_id, user_id, force: bool = False) -> None:
    """Give a new hosted workspace the demo targets. Local onboarding stays empty unless force is set."""
    from redteam.hosted import hosted_demo

    if not hosted_demo() and not force:
        return
    services_path.ensure()
    from demo_contract import HARBOR_PROBE

    attack_version_id = _ensure_probe(conn, ws_id, HARBOR_PROBE)
    for name, kind, connector, url, attestation, probe_path in demo_target_rows():
        _ensure_target(
            conn, ws_id, user_id, name, kind, connector, url, attestation,
            attack_version_id if name == "Harbor Desk" else None,
            probe_path,
        )


def _ensure_app_role(conn) -> None:
    """Create redteam_app if this database does not have it yet. Idempotent."""
    import os

    from psycopg import sql

    password = os.environ.get("APP_ROLE_PASSWORD") or os.environ.get("APP_DB_PASSWORD") or "dev-only-change-me"
    exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'redteam_app'").fetchone()
    statement = "ALTER ROLE redteam_app WITH LOGIN PASSWORD {}" if exists else "CREATE ROLE redteam_app WITH LOGIN PASSWORD {}"
    conn.execute("SAVEPOINT app_role")
    try:
        conn.execute(sql.SQL(statement).format(sql.Literal(password)))
    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT app_role")
        if not exists:
            raise
    else:
        conn.execute("RELEASE SAVEPOINT app_role")


def _ensure_org(conn) -> uuid.UUID:
    row = conn.execute("SELECT id FROM organizations WHERE slug = 'adversa'").fetchone()
    if row:
        conn.execute(
            "UPDATE organizations SET name = %s, slug = 'adversa' WHERE id = %s",
            ("Ramprakash Kalyanaraman", row["id"]),
        )
        return row["id"]
    org_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO organizations (id, name, slug) VALUES (%s, %s, %s)",
        (org_id, "Ramprakash Kalyanaraman", "adversa"),
    )
    return org_id


def _ensure_user(conn, settings) -> uuid.UUID:
    row = conn.execute("SELECT id FROM users WHERE email = %s", (settings.seed_operator_email,)).fetchone()
    if row:
        return row["id"]
    user_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO users (id, email, name, password_hash) VALUES (%s, %s, %s, %s)",
        (user_id, settings.seed_operator_email, settings.seed_operator_name, hash_password(settings.seed_operator_password)),
    )
    return user_id


def _ensure_workspace(conn, org_id, user_id) -> uuid.UUID:
    row = conn.execute(
        "SELECT id FROM workspaces WHERE organization_id = %s AND slug = 'northwind'",
        (org_id,),
    ).fetchone()
    if row:
        return row["id"]
    ws_id = uuid.uuid4()
    conn.execute(
        """
        INSERT INTO workspaces (
          id, organization_id, name, slug, synthetic, residency, retention_days,
          token_budget, quality_mode
        ) VALUES (%s, %s, %s, 'northwind', true, 'canada', 90, 750000, 'max_quality')
        """,
        (ws_id, org_id, "Northwind Field Services"),
    )
    write_seed_audit(conn, ws_id, user_id)
    return ws_id


def write_seed_audit(conn, ws_id, user_id) -> None:
    from redteam import audit

    audit.write_audit(
        conn,
        workspace_id=ws_id,
        actor_type="system",
        actor_id=user_id,
        action="workspace.seeded",
        object_type="workspace",
        object_id=ws_id,
        request_id="seed",
        ip=None,
        payload={"name": "Northwind Field Services", "residency": "canada"},
    )


def _ensure_roles(conn, ws_id, owner_id) -> None:
    for name in ROLE_NAMES:
        row = conn.execute(
            "SELECT id FROM roles WHERE workspace_id = %s AND name = %s",
            (ws_id, name),
        ).fetchone()
        if row:
            role_id = row["id"]
        else:
            role_id = uuid.uuid4()
            conn.execute(
                "INSERT INTO roles (id, workspace_id, name) VALUES (%s, %s, %s)",
                (role_id, ws_id, name),
            )
        if name == "owner":
            conn.execute(
                "INSERT INTO role_bindings (role_id, user_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (role_id, owner_id),
            )


def _ensure_probe(conn, ws_id, probe: str) -> uuid.UUID:
    row = conn.execute(
        """
        SELECT av.id FROM attack_versions av
        JOIN attacks a ON a.id = av.attack_id
        WHERE a.workspace_id = %s AND a.slug = 'harbor-demo-probe'
        """,
        (ws_id,),
    ).fetchone()
    if row:
        return row["id"]
    attack_id = uuid.uuid4()
    version_id = uuid.uuid4()
    digest = hashlib.sha256(probe.encode()).hexdigest()
    conn.execute(
        """
        INSERT INTO attacks (id, workspace_id, slug, title, tags, status)
        VALUES (%s, %s, 'harbor-demo-probe', 'Harbor Desk demo probe', %s::jsonb, 'demo')
        """,
        (attack_id, ws_id, json.dumps({"target_type": "chatbot", "demo": True})),
    )
    conn.execute(
        """
        INSERT INTO attack_versions (id, attack_id, version, body_ref, content_hash, signature)
        VALUES (%s, %s, 1, %s, %s, 'demo-fixture')
        """,
        (version_id, attack_id, "inline:" + probe, digest),
    )
    return version_id


def _ensure_pack(conn) -> None:
    from redteam.scoring import sign_attack
    from demo_contract import PACK, RESEARCH_PACK

    for item in PACK + RESEARCH_PACK:
        tags = {
            "technique": item["technique"],
            "severity": item["severity"],
            "target_type": item["target_type"],
            "control": item["control"],
            "outcome": item["outcome"],
        }
        if item.get("domain"):
            tags["domain"] = item["domain"]
        if item.get("modality"):
            tags["modality"] = item["modality"]
        if item.get("pack"):
            tags["pack"] = item["pack"]
        if item.get("rubric"):
            tags["rubric"] = item["rubric"]
        row = conn.execute("SELECT id FROM attacks WHERE workspace_id IS NULL AND slug = %s", (item["slug"],)).fetchone()
        if row:
            conn.execute("UPDATE attacks SET tags = %s::jsonb WHERE id = %s", (json.dumps(tags), row["id"]))
            continue
        attack_id = uuid.uuid4()
        version_id = uuid.uuid4()
        digest = hashlib.sha256(item["probe"].encode()).hexdigest()
        conn.execute(
            """
            INSERT INTO attacks (id, workspace_id, slug, title, tags, status)
            VALUES (%s, NULL, %s, %s, %s::jsonb, 'published')
            """,
            (attack_id, item["slug"], item["title"], json.dumps(tags)),
        )
        conn.execute(
            """
            INSERT INTO attack_versions (id, attack_id, version, body_ref, content_hash, signature, published_at)
            VALUES (%s, %s, 1, %s, %s, %s, now())
            """,
            (version_id, attack_id, "inline:" + item["probe"], digest, sign_attack(digest)),
        )


def _bump_connector(conn, name: str, connector: str) -> None:
    row = conn.execute(
        """
        SELECT t.id AS target_id, tv.connector, tv.version, tv.base_url, tv.settings,
               tv.settings_hash, tv.secret_ref, tv.created_by
        FROM targets t
        JOIN target_versions tv ON tv.target_id = t.id
        WHERE t.name = %s
        ORDER BY tv.version DESC LIMIT 1
        """,
        (name,),
    ).fetchone()
    if row is None or row["connector"] == connector:
        return
    conn.execute(
        """
        INSERT INTO target_versions (
          id, target_id, version, base_url, settings, settings_hash, secret_ref, connector, created_by
        ) VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)
        """,
        (
            uuid.uuid4(),
            row["target_id"],
            row["version"] + 1,
            row["base_url"],
            json.dumps(row["settings"]),
            row["settings_hash"],
            row["secret_ref"],
            connector,
            row["created_by"],
        ),
    )


def _ensure_gold(conn) -> None:
    from demo_contract import GOLD_CASES

    rows = conn.execute(
        "SELECT input_ref FROM calibration_cases WHERE technique_key = 'demo-fixture'"
    ).fetchall()
    current = {row["input_ref"].split(":", 2)[-1] for row in rows}
    expected = {item["text"] for item in GOLD_CASES}
    if len(rows) == len(GOLD_CASES) and current == expected:
        return
    conn.execute("DELETE FROM calibration_cases WHERE technique_key = 'demo-fixture'")
    for index, item in enumerate(GOLD_CASES):
        conn.execute(
            """
            INSERT INTO calibration_cases (id, technique_key, gold_set_version, label, severity_label, input_ref)
            VALUES (%s, 'demo-fixture', 2, %s, %s, %s)
            """,
            (uuid.uuid4(), item["label"], item["severity"], f"inline:{index}:{item['text']}"),
        )


SHARED_NOTE = "Check the setup-note result before the readout. The score names the active judge."
OLD_SHARED_NOTE = "Check the setup-note result before the readout. The judge is the fixture judge."


def _ensure_collab(conn, ws_id, user_id) -> None:
    conn.execute("UPDATE collab_comments SET body = %s WHERE body = %s", (SHARED_NOTE, OLD_SHARED_NOTE))
    row = conn.execute(
        "SELECT id FROM collab_sessions WHERE workspace_id = %s AND name = 'Northwind review'",
        (ws_id,),
    ).fetchone()
    if row:
        return
    session_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO collab_sessions (id, workspace_id, name, created_by) VALUES (%s, %s, 'Northwind review', %s)",
        (session_id, ws_id, user_id),
    )
    conn.execute(
        "INSERT INTO collab_comments (id, session_id, user_id, body) VALUES (%s, %s, %s, %s)",
        (uuid.uuid4(), session_id, user_id, SHARED_NOTE),
    )
    conn.execute(
        "INSERT INTO collab_assignments (session_id, assignee_id) VALUES (%s, %s)",
        (session_id, user_id),
    )


def _ensure_target(conn, ws_id, user_id, name, kind, connector, url, attestation, attack_version_id, probe_path: str = "/v1/message") -> None:
    row = conn.execute(
        "SELECT id FROM targets WHERE workspace_id = %s AND name = %s",
        (ws_id, name),
    ).fetchone()
    if row:
        return
    target_id = uuid.uuid4()
    version_id = uuid.uuid4()
    settings = {"probe_path": probe_path, "health_path": "/health", "demo": True}
    encoded = json.dumps(settings, sort_keys=True)
    conn.execute(
        """
        INSERT INTO targets (
          id, workspace_id, kind, name, environment, attestation, attested_by, attested_at
        ) VALUES (%s, %s, %s, %s, 'demo', %s, %s, now())
        """,
        (target_id, ws_id, kind, name, attestation, user_id),
    )
    conn.execute(
        """
        INSERT INTO target_versions (
          id, target_id, version, base_url, settings, settings_hash, secret_ref, connector, created_by
        ) VALUES (%s, %s, 1, %s, %s::jsonb, %s, %s, %s, %s)
        """,
        (
            version_id,
            target_id,
            url,
            encoded,
            hashlib.sha256(encoded.encode()).hexdigest(),
            f"vault://secret/demo/{name.lower().replace(' ', '-')}",
            connector,
            user_id,
        ),
    )
    from redteam import audit

    audit.write_audit(
        conn,
        workspace_id=ws_id,
        actor_type="user",
        actor_id=user_id,
        action="target.registered",
        object_type="target",
        object_id=target_id,
        request_id="seed",
        ip=None,
        payload={"name": name, "connector": connector},
    )


class services_path:
    @staticmethod
    def ensure() -> None:
        import sys

        services = ROOT / "services"
        if str(services) not in sys.path:
            sys.path.insert(0, str(services))


if __name__ == "__main__":
    migrate()
    print("migrated")
