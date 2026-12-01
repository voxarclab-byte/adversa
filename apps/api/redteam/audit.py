import hashlib
import json
import uuid
from typing import Any

DENY_KEYS = {
    "password",
    "password_hash",
    "session",
    "token",
    "secret",
    "authorization",
    "canary",
    "agentledger_ingest_key",
}


def _scrub(payload: dict[str, Any]) -> dict[str, Any]:
    clean = {}
    for key, value in payload.items():
        if key.lower() in DENY_KEYS or "secret" in key.lower() or "password" in key.lower():
            continue
        clean[key] = value
    return clean


def write_audit(conn, *, workspace_id, actor_type: str, actor_id, action: str, object_type: str, object_id, request_id: str, ip: str | None, payload: dict | None = None) -> None:
    body = _scrub(payload or {})
    previous = conn.execute(
        "SELECT row_hash FROM audit_events WHERE workspace_id IS NOT DISTINCT FROM %s ORDER BY occurred_at DESC, id DESC LIMIT 1",
        (workspace_id,),
    ).fetchone()
    prev_hash = previous["row_hash"] if previous else None
    event_id = uuid.uuid4()
    material = json.dumps(
        {
            "id": str(event_id),
            "action": action,
            "object_type": object_type,
            "object_id": str(object_id) if object_id else None,
            "payload": body,
            "prev": prev_hash,
        },
        sort_keys=True,
    )
    row_hash = hashlib.sha256(material.encode()).hexdigest()
    conn.execute(
        """
        INSERT INTO audit_events (
          id, workspace_id, actor_type, actor_id, action, object_type, object_id,
          request_id, ip, payload, prev_hash, row_hash
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
        """,
        (
            event_id,
            workspace_id,
            actor_type,
            actor_id,
            action,
            object_type,
            object_id,
            request_id,
            ip,
            json.dumps(body),
            prev_hash,
            row_hash,
        ),
    )
