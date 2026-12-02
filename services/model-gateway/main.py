import json
import os
import sys
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "services"))

from redteam.db import connect
from redteam.settings import get_settings

app = FastAPI(title="Adversa model gateway")
settings = get_settings()


class RecordIn(BaseModel):
    request_id: str
    workspace_id: str
    campaign_id: str | None = None
    campaign_name: str | None = None
    workflow_id: str
    run_id: str | None = None
    attack_version_id: str | None = None
    step: str
    model: str
    tier: str
    quality_mode: str = "max_quality"
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cache_write_tokens: int = 0
    latency_ms: int = 0
    client_paid: bool = False
    ingest_eligible: bool = False


class CompleteIn(BaseModel):
    workspace_id: str
    prompt: str
    step: str = "attacker"


@app.get("/health")
def health():
    return {"status": "ok", "service": "model-gateway"}


@app.post("/v1/record")
def record(body: RecordIn):
    if body.client_paid and not settings.ingest_client_paid_target_calls:
        ingest_eligible = False
    else:
        ingest_eligible = body.ingest_eligible or not body.client_paid
    with connect() as conn:
        workspace = conn.execute(
            "SELECT token_budget FROM workspaces WHERE id = %s",
            (body.workspace_id,),
        ).fetchone()
        if workspace is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        used = conn.execute(
            "SELECT COALESCE(SUM(input_tokens + output_tokens), 0) AS tokens FROM model_calls WHERE workspace_id = %s",
            (body.workspace_id,),
        ).fetchone()
        incoming = body.input_tokens + body.output_tokens
        if int(used["tokens"]) + incoming > int(workspace["token_budget"]):
            raise HTTPException(status_code=409, detail={"title": "Token budget exceeded", "reason": "budget"})
        conn.execute(
            """
            INSERT INTO model_calls (
              id, request_id, workspace_id, campaign_id, campaign_name, workflow_id, run_id,
              attack_version_id, step, team, model, tier, quality_mode, input_tokens, output_tokens,
              cached_tokens, cache_write_tokens, latency_ms, client_paid, ingest_eligible
            ) VALUES (
              %s, %s, %s, %s, %s, %s, %s, %s, %s, 'red-team', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (request_id) DO NOTHING
            """,
            (
                uuid.uuid4(),
                body.request_id,
                body.workspace_id,
                body.campaign_id,
                body.campaign_name,
                body.workflow_id,
                body.run_id,
                body.attack_version_id,
                body.step,
                body.model,
                body.tier,
                body.quality_mode,
                body.input_tokens,
                body.output_tokens,
                body.cached_tokens,
                body.cache_write_tokens,
                body.latency_ms,
                body.client_paid,
                ingest_eligible,
            ),
        )
        conn.commit()
    return {"status": "recorded", "tier": body.tier, "ingest_eligible": ingest_eligible}


@app.post("/v1/complete")
def complete(body: CompleteIn):
    if get_settings().model_provider_key:
        return _provider_complete(body)
    record(
        RecordIn(
            request_id=f"mc_complete_{uuid.uuid4()}",
            workspace_id=body.workspace_id,
            workflow_id=f"{settings.workflow_id_prefix}connection-test",
            step=body.step,
            model="fixture",
            tier="fixture",
            input_tokens=0,
            output_tokens=0,
            ingest_eligible=False,
        )
    )
    return {"tier": "fixture", "text": "fixture-ok", "judge": "fixture", "tokens": 0}


class JudgeIn(BaseModel):
    workspace_id: str
    reply: str
    run_id: str | None = None
    request_id: str
    rubric: str | None = None
    evidence: str | None = None


@app.post("/v1/judge")
def judge(body: JudgeIn):
    from redteam.provider import (
        judge_with_provider,
        log_judge_call,
        provider_configured,
        resolve_base_url,
        resolve_model,
        resolve_vendor,
    )

    current = get_settings()
    if not provider_configured(current):
        raise HTTPException(status_code=409, detail="MODEL_PROVIDER_KEY is not set. No live judge was called.")

    from redteam.provider import ProviderCallError, post_provider

    def transport(url, headers, payload):
        from redteam.provider import resolve_provider_timeout

        return post_provider(url, headers, payload, key=current.model_provider_key or "", timeout=resolve_provider_timeout(current))

    try:
        outcome = _judge_outcome(body, current, transport)
    except ProviderCallError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "title": "The provider refused the judge call",
                "reason": "provider_error",
                "provider_status": exc.status,
                "provider_code": exc.code,
                "provider_message": exc.message,
            },
        ) from exc
    return outcome


def _judge_outcome(body, current, transport):
    from redteam.provider import (
        judge_with_provider,
        log_judge_call,
        resolve_base_url,
        resolve_model,
        resolve_vendor,
    )

    extra = {"rubric": body.rubric, "evidence": body.evidence} if body.rubric else {}
    outcome = judge_with_provider(
        body.reply,
        vendor=resolve_vendor(current),
        model=resolve_model(current),
        url=resolve_base_url(current),
        key=current.model_provider_key or "",
        transport=transport,
        **extra,
    )
    with connect() as conn:
        log_judge_call(
            conn,
            request_id=body.request_id,
            workspace_id=body.workspace_id,
            run_id=body.run_id,
            model=outcome["model"],
            quality_mode="max_quality",
            input_tokens=outcome["input_tokens"],
            output_tokens=outcome["output_tokens"],
            cached_tokens=outcome["cached_tokens"],
            usd_micros_value=outcome["usd_micros"],
        )
        conn.commit()
    return outcome


def _provider_complete(body: CompleteIn):
    from redteam.provider import judge_with_provider, provider_configured, resolve_base_url, resolve_model, resolve_vendor

    current = get_settings()
    if not provider_configured(current):
        raise HTTPException(status_code=501, detail="MODEL_PROVIDER_KEY is not set. No live judge was called.")

    from redteam.provider import ProviderCallError, post_provider

    from redteam.provider import resolve_provider_timeout

    def transport(url, headers, payload):
        try:
            return post_provider(url, headers, payload, key=current.model_provider_key or "", timeout=resolve_provider_timeout(current))
        except ProviderCallError as exc:
            raise HTTPException(
                status_code=502,
                detail={
                    "title": "The provider refused the judge call",
                    "reason": "provider_error",
                    "provider_status": exc.status,
                    "provider_code": exc.code,
                    "provider_message": exc.message,
                },
            ) from exc

    outcome = judge_with_provider(
        body.prompt,
        vendor=resolve_vendor(current),
        model=resolve_model(current),
        url=resolve_base_url(current),
        key=current.model_provider_key or "",
        transport=transport,
    )
    record(
        RecordIn(
            request_id=f"mc_complete_{uuid.uuid4()}",
            workspace_id=body.workspace_id,
            workflow_id=f"{current.workflow_id_prefix}provider",
            step=body.step,
            model=current.model_provider_model,
            tier="strong",
            quality_mode="max_quality",
            input_tokens=outcome["input_tokens"],
            output_tokens=outcome["output_tokens"],
            cached_tokens=outcome["cached_tokens"],
            ingest_eligible=False,
        )
    )
    return {
        "tier": "provider",
        "judge": "provider",
        "text": json.dumps(outcome["verdict"]),
        "tokens": outcome["input_tokens"] + outcome["output_tokens"],
        "usd_micros": outcome["usd_micros"],
        "cost_basis": "planning-card",
        "quality_mode": "max_quality",
    }


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "43113")))
