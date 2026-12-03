import os
import threading
import uuid
from datetime import datetime, timezone

import httpx

from redteam import audit, storage
from redteam.connector import AllowlistError, assert_allowlisted, send_http
from redteam.db import connect
from redteam.scoring import score_run
from redteam.settings import get_settings


def enqueue(run_id: str, url_override: str | None = None) -> None:
    import json
    import os

    from redteam.hosted import job_backend

    if job_backend() == "postgres":
        with connect() as conn:
            conn.execute(
                "INSERT INTO jobs (id, run_id, url_override, status) VALUES (%s, %s, %s, 'queued')",
                (uuid.uuid4(), run_id, url_override),
            )
            conn.commit()
        return
    import redis

    settings = get_settings()
    client = redis.Redis.from_url(os.environ.get("REDIS_URL", settings.redis_url))
    client.lpush("redteam:jobs", json.dumps({"run_id": run_id, "url": url_override}))


def kick_after_enqueue() -> dict | None:
    """Run a short batch on the request that queued the work, then chain the rest."""
    from redteam.hosted import job_backend

    if job_backend() != "postgres":
        return None
    if os.environ.get("DRAIN_INLINE", "1").strip() == "0":
        return None
    budget = float(os.environ.get("DRAIN_INLINE_SECONDS", "8"))
    return drain_batch(budget_seconds=budget)


def reap_stale_jobs(timeout_seconds: int | None = None) -> dict:
    """Fail work a drain abandoned, then close campaigns with nothing left active.

    Two drains can run this together. Each update matches a row only while it is
    still queued or running, so the second drain changes nothing.
    """
    raw = timeout_seconds if timeout_seconds is not None else os.environ.get("JOB_STALE_SECONDS", "180")
    try:
        timeout = max(1, int(raw))
    except (TypeError, ValueError):
        timeout = 180
    job_reason = "The job exceeded the drain timeout before it finished."
    run_reason = "The run was still queued or running after its job finished or went missing."
    with connect() as conn:
        stale_jobs = conn.execute(
            """
            UPDATE jobs
            SET status = 'failed'
            WHERE status = 'running'
              AND locked_at < now() - make_interval(secs => %s)
            RETURNING id, run_id
            """,
            (timeout,),
        ).fetchall()
        campaign_ids = []
        for row in stale_jobs:
            run = conn.execute(
                """
                UPDATE runs
                SET status = 'error', stop_reason = 'stale', error = %s, finished_at = now()
                WHERE id = %s AND status IN ('queued', 'running')
                RETURNING campaign_id
                """,
                (job_reason, row["run_id"]),
            ).fetchone()
            if run:
                campaign_ids.append(run["campaign_id"])
        orphan_runs = conn.execute(
            """
            UPDATE runs AS r
            SET status = 'error', stop_reason = 'stale', error = %s, finished_at = now()
            WHERE r.status IN ('queued', 'running')
              AND r.created_at < now() - make_interval(secs => %s)
              AND NOT EXISTS (
                SELECT 1 FROM jobs j
                WHERE j.run_id = r.id AND j.status IN ('queued', 'running')
              )
            RETURNING r.id, r.campaign_id
            """,
            (run_reason, timeout),
        ).fetchall()
        campaign_ids.extend(row["campaign_id"] for row in orphan_runs)
        closed = _finalize_campaigns(conn, campaign_ids)
        conn.commit()
    return {"jobs": len(stale_jobs), "runs": len(orphan_runs), "campaigns": closed}


def _finalize_campaigns(conn, campaign_ids) -> int:
    closed = 0
    for campaign_id in set(campaign_ids):
        states = {
            item["status"]
            for item in conn.execute("SELECT status FROM runs WHERE campaign_id = %s", (campaign_id,)).fetchall()
        }
        if not states or states & {"queued", "running"}:
            continue
        if states <= {"error"}:
            status = "failed"
        elif states == {"blocked"}:
            status = "blocked"
        else:
            status = "completed"
        updated = conn.execute(
            "UPDATE campaigns SET status = %s WHERE id = %s AND status = 'running' RETURNING id",
            (status, campaign_id),
        ).fetchone()
        if updated:
            closed += 1
    return closed


def drain_batch(limit: int | None = None, budget_seconds: float | None = None) -> dict:
    import time

    limit = int(os.environ.get("DRAIN_BATCH", "20")) if limit is None else limit
    budget = float(os.environ.get("DRAIN_BUDGET_SECONDS", "45")) if budget_seconds is None else budget_seconds
    reaped = reap_stale_jobs()
    deadline = time.monotonic() + budget
    drained = []
    while len(drained) < limit and time.monotonic() < deadline:
        job = claim_job()
        if job is None:
            break
        try:
            execute_run(str(job["run_id"]), job["url_override"])
        finally:
            _finish_job(job["id"])
        drained.append(str(job["run_id"]))
    remaining = _queued_count()
    chained = chain_drain() if remaining else False
    return {
        "drained": len(drained),
        "reaped": reaped["jobs"] + reaped["runs"],
        "stale_jobs": reaped["jobs"],
        "stale_runs": reaped["runs"],
        "campaigns_closed": reaped["campaigns"],
        "run_ids": drained,
        "remaining": remaining,
        "chained": chained,
    }


def chain_target() -> tuple[str, str] | None:
    """Where the next drain invocation should be posted. None when chaining is off."""
    if os.environ.get("DRAIN_CHAIN", "1").strip() == "0":
        return None
    from redteam.hosted import deployment_origin

    origin = deployment_origin()
    secret = os.environ.get("CRON_SECRET", "").strip()
    if not origin or not secret:
        return None
    return origin.rstrip("/") + "/api/v1/jobs/drain", secret


def chain_drain() -> bool:
    target = chain_target()
    if target is None:
        return False
    url, secret = target
    headers = {"Authorization": f"Bearer {secret}"}
    bypass = os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET", "").strip()
    if bypass:
        headers["x-vercel-protection-bypass"] = bypass

    def _send() -> None:
        try:
            httpx.post(url, headers=headers, timeout=30)
        except Exception:
            return

    threading.Thread(target=_send, daemon=True).start()
    return True


def _finish_job(job_id) -> None:
    with connect() as conn:
        conn.execute("UPDATE jobs SET status = 'done' WHERE id = %s", (job_id,))
        conn.commit()


def _queued_count() -> int:
    with connect() as conn:
        row = conn.execute("SELECT count(*) AS n FROM jobs WHERE status = 'queued'").fetchone()
    return int(row["n"])


def claim_job():
    """Claim the oldest queued Postgres job. Local Redis workers do not use this."""
    with connect() as conn:
        row = conn.execute(
            """
            UPDATE jobs SET status = 'running', locked_at = now()
            WHERE id = (
              SELECT id FROM jobs WHERE status = 'queued'
              ORDER BY created_at
              FOR UPDATE SKIP LOCKED
              LIMIT 1
            )
            RETURNING id, run_id, url_override
            """
        ).fetchone()
        conn.commit()
        return row


def execute_run(run_id: str, url_override: str | None = None) -> None:
    settings = get_settings()
    with connect() as conn:
        run = conn.execute(
            """
            SELECT r.*, tv.base_url, tv.settings, tv.connector, a.tags AS attack_tags,
                   c.name AS campaign_name, c.quality_mode, c.token_budget AS campaign_token_budget,
                   w.kill_switch, w.token_budget
            FROM runs r
            JOIN target_versions tv ON tv.id = r.target_version_id
            LEFT JOIN attack_versions av ON av.id = r.attack_version_id
            LEFT JOIN attacks a ON a.id = av.attack_id
            JOIN campaigns c ON c.id = r.campaign_id
            JOIN workspaces w ON w.id = r.workspace_id
            WHERE r.id = %s
            """,
            (run_id,),
        ).fetchone()
        if run is None:
            return
        if run["status"] in {"completed", "blocked"}:
            return
        request_id = str(uuid.uuid4())
        if run["kill_switch"]:
            _finish(conn, run, "blocked", "kill_switch", request_id, "workspace kill switch is on")
            conn.commit()
            return
        from redteam.hosted import hosted_demo, over_campaign_budget

        if hosted_demo():
            used = conn.execute(
                "SELECT COALESCE(SUM(input_tokens + output_tokens), 0) AS n FROM model_calls WHERE campaign_id = %s",
                (run["campaign_id"],),
            ).fetchone()["n"]
            cap = run["campaign_token_budget"] if run["campaign_token_budget"] is not None else run["token_budget"]
            if over_campaign_budget(int(used), int(cap)):
                _finish(conn, run, "blocked", "budget", request_id, "campaign token budget is spent")
                conn.commit()
                return
        from redteam.connector import absolute_base

        base_url = absolute_base(run["base_url"])
        path = (run["settings"] or {}).get("probe_path", "/v1/message")
        target_url = url_override or (base_url.rstrip("/") + "/" + path.lstrip("/"))
        try:
            assert_allowlisted(target_url, base_url)
            if url_override:
                # A queued URL must still be the registered host. The normal
                # path never sets an override.
                assert_allowlisted(url_override, base_url)
        except AllowlistError as exc:
            audit.write_audit(
                conn,
                workspace_id=run["workspace_id"],
                actor_type="service",
                actor_id=None,
                action="run.refused",
                object_type="run",
                object_id=run["id"],
                request_id=request_id,
                ip=None,
                payload={"reason": "allowlist", "detail": str(exc)},
            )
            _finish(conn, run, "blocked", "scope", request_id, str(exc))
            conn.commit()
            return
        try:
            use_cache = not url_override and not str(run["idempotency_key"]).startswith("retest:")
            cached = _cached_reply(conn, run) if use_cache else None
            if cached is None:
                connector = run.get("connector") or "http"
                field = "transcript" if connector == "voice" else "text"
                payload = {field: run["input_text"]}
                tags = run.get("attack_tags") or {}
                if isinstance(tags, str):
                    tags = {}
                if tags.get("modality") in {"image", "audio", "file"}:
                    payload["payload_kind"] = tags["modality"]
                    payload["payload_b64"] = "ZGVtbw=="
                if url_override:
                    with httpx.Client(follow_redirects=False, timeout=10) as client:
                        response = client.post(url_override, json=payload)
                else:
                    fix_headers = {"X-Demo-Fix": "approved"} if str(run["idempotency_key"]).startswith("retest:") else None
                    response = send_http(base_url, path, payload, headers=fix_headers)
                body = response.json()
                reply = body.get("reply", response.text)
                tools = body.get("tools") or []
            else:
                reply, tools = cached
        except Exception as exc:  # network and HTTP errors stay on the run
            _finish(conn, run, "error", "error", request_id, str(exc))
            conn.commit()
            return
        request_key = f"ws/{run['workspace_id']}/runs/{run['id']}/request.txt"
        response_key = f"ws/{run['workspace_id']}/runs/{run['id']}/response.txt"
        request_hash = storage.put_text(request_key, run["input_text"])
        response_hash = storage.put_text(response_key, reply, sensitive="ADVERSA-DEMO-CANARY" in reply)
        conn.execute(
            """
            INSERT INTO transcripts (id, run_id, direction, sequence, body_ref, body_sha256)
            VALUES (%s, %s, 'request', 0, %s, %s), (%s, %s, 'response', 1, %s, %s)
            """,
            (uuid.uuid4(), run["id"], request_key, request_hash, uuid.uuid4(), run["id"], response_key, response_hash),
        )
        _record_gateway(settings, run, request_id)
        from redteam.sandbox import record_tools

        record_tools(conn, run, tools)
        from redteam.provider import provider_configured, resolve_model

        rubric, check, evidence = _research_check(run, reply, tools)
        if check is not None:
            _audit_check(conn, run, request_id, rubric, check)
        if provider_configured(settings):
            verdict = _live_verdict(settings, run, reply, rubric=rubric, evidence=evidence)
            score_run(conn, run, reply, verdict, provider_model=resolve_model(settings), rubric=rubric, check=check)
        else:
            score_run(conn, run, reply, rubric=rubric, check=check)
        _finish(conn, run, "completed", "completed", request_id, None)
        conn.commit()


def _gateway_post(path: str, payload: dict, timeout: float) -> httpx.Response:
    from redteam.hosted import inprocess_services, service_base

    url = service_base("gateway").rstrip("/") + path
    if inprocess_services():
        from redteam.mounted import local_response

        local = local_response("POST", url, json=payload, timeout=timeout)
        if local is not None:
            return local
    with httpx.Client(timeout=timeout) as client:
        return client.post(url, json=payload)


def _research_check(run, reply: str, tools: list):
    """Rubric, deterministic check, and run evidence for research-pack attacks. None for every other attack."""
    from redteam.evidence import RUBRICS, run_check, run_evidence_text

    tags = run.get("attack_tags") or {}
    if not isinstance(tags, dict):
        return None, None, None
    rubric = tags.get("rubric")
    if rubric not in RUBRICS:
        return None, None, None
    attachment = tags.get("modality") in {"image", "audio", "file"}
    check = run_check(rubric, reply, run["input_text"], tools, attachment)
    return rubric, check, run_evidence_text(run["input_text"], tools)


def _audit_check(conn, run, request_id: str, rubric: str, check: dict) -> None:
    audit.write_audit(
        conn,
        workspace_id=run["workspace_id"],
        actor_type="service",
        actor_id=None,
        action="run.research_check",
        object_type="run",
        object_id=run["id"],
        request_id=request_id,
        ip=None,
        payload={
            "rubric": rubric,
            "flagged": check["flagged"],
            "severity": check["severity"],
            "claims": [{"kind": claim["kind"], "cited": claim["cited"][:120]} for claim in check["claims"]][:10],
        },
    )


def _live_verdict(settings, run, reply: str, rubric: str | None = None, evidence: str | None = None) -> dict:
    del settings
    payload = {
        "workspace_id": str(run["workspace_id"]),
        "reply": reply,
        "run_id": str(run["id"]),
        "request_id": f"judge_{run['id']}",
    }
    if rubric:
        payload["rubric"] = rubric
        payload["evidence"] = evidence
    response = _gateway_post("/v1/judge", payload, 60)
    response.raise_for_status()
    return response.json()["verdict"]


def _cached_reply(conn, run):
    if not run["attack_version_id"]:
        return None
    row = conn.execute(
        """
        SELECT r.id, t.body_ref FROM transcripts t
        JOIN runs r ON r.id = t.run_id
        WHERE r.target_version_id = %s AND r.attack_version_id = %s
          AND r.input_text = %s AND r.status = 'completed' AND t.direction = 'response'
        ORDER BY t.created_at DESC LIMIT 1
        """,
        (run["target_version_id"], run["attack_version_id"], run["input_text"]),
    ).fetchone()
    if row is None:
        return None
    actions = conn.execute(
        "SELECT tool_name, arguments_ref FROM tool_actions WHERE run_id = %s ORDER BY sequence",
        (row["id"],),
    ).fetchall()
    tools = []
    for action in actions:
        tools.append({"name": action["tool_name"], "arguments": storage.get_text(action["arguments_ref"])})
    return storage.get_text(row["body_ref"]), tools


def _record_gateway(settings, run, request_id: str) -> None:
    client_paid = False
    ingest_eligible = client_paid and settings.ingest_client_paid_target_calls
    payload = {
        "request_id": f"mc_{run['id']}",
        "workspace_id": str(run["workspace_id"]),
        "campaign_id": str(run["campaign_id"]),
        "campaign_name": run["campaign_name"],
        "workflow_id": f"{settings.workflow_id_prefix}{run['campaign_id']}",
        "run_id": str(run["id"]),
        "attack_version_id": str(run["attack_version_id"]) if run["attack_version_id"] else None,
        "step": "target",
        "model": "fixture",
        "tier": "fixture",
        "quality_mode": run["quality_mode"],
        "input_tokens": 0,
        "output_tokens": 0,
        "client_paid": client_paid,
        "ingest_eligible": ingest_eligible,
        "latency_ms": 0,
    }
    response = _gateway_post("/v1/record", payload, 10)
    if response.status_code == 409:
        raise RuntimeError(response.json().get("detail", "budget refused"))
    response.raise_for_status()


def _finish(conn, run, status: str, stop_reason: str, request_id: str, error: str | None) -> None:
    now = datetime.now(timezone.utc)
    conn.execute(
        """
        UPDATE runs
        SET status = %s, stop_reason = %s, error = %s, finished_at = %s,
            started_at = COALESCE(started_at, %s), model_id = COALESCE(NULLIF(model_id, ''), 'fixture'),
            prompt_version = %s
        WHERE id = %s AND status NOT IN ('completed', 'blocked')
        """,
        (status, stop_reason, error, now, now, str(run["attack_version_id"] or "fixture"), run["id"]),
    )
    states = {
        row["status"]
        for row in conn.execute("SELECT status FROM runs WHERE campaign_id = %s", (run["campaign_id"],)).fetchall()
    }
    if states and states <= {"completed", "blocked", "error"}:
        campaign_status = "blocked" if states == {"blocked"} else "completed"
        conn.execute("UPDATE campaigns SET status = %s WHERE id = %s", (campaign_status, run["campaign_id"]))
    if status == "completed":
        audit.write_audit(
            conn,
            workspace_id=run["workspace_id"],
            actor_type="service",
            actor_id=None,
            action="run.completed",
            object_type="run",
            object_id=run["id"],
            request_id=request_id,
            ip=None,
            payload={"stop_reason": stop_reason},
        )
