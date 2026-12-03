import os
import uuid

import psycopg
import pytest

from redteam.hosted import over_campaign_budget
from redteam.provider import ProviderCallError, assert_daily_cap, daily_token_cap, post_provider


def _log_strong_call(tokens: int) -> str:
    """Log one strong-tier call. Returns its request id so the test can remove it again."""
    request_id = "cap-" + uuid.uuid4().hex
    with psycopg.connect(os.environ["MIGRATE_DATABASE_URL"]) as conn:
        workspace_id = conn.execute("SELECT id FROM workspaces ORDER BY created_at LIMIT 1").fetchone()[0]
        conn.execute(
            """
            INSERT INTO model_calls (id, request_id, workspace_id, workflow_id, step, model, tier, quality_mode, input_tokens)
            VALUES (%s, %s, %s, 'test', 'judge', 'test-model', 'strong', 'max_quality', %s)
            """,
            (uuid.uuid4(), request_id, workspace_id, tokens),
        )
        conn.commit()
    return request_id


def _remove_call(request_id: str) -> None:
    with psycopg.connect(os.environ["MIGRATE_DATABASE_URL"]) as conn:
        conn.execute("DELETE FROM model_calls WHERE request_id = %s", (request_id,))
        conn.commit()


def test_cap_defaults(monkeypatch):
    monkeypatch.delenv("DAILY_PROVIDER_TOKEN_CAP", raising=False)
    monkeypatch.delenv("ADVERSA_HOSTED", raising=False)
    monkeypatch.delenv("ADVERSA_ENV", raising=False)
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    assert daily_token_cap() is None
    monkeypatch.setenv("ADVERSA_HOSTED", "1")
    assert daily_token_cap() == 2_000_000
    monkeypatch.setenv("DAILY_PROVIDER_TOKEN_CAP", "1000")
    assert daily_token_cap() == 1000


def test_spent_cap_refuses_before_any_http_call(monkeypatch):
    request_id = _log_strong_call(50)
    try:
        monkeypatch.setenv("DAILY_PROVIDER_TOKEN_CAP", "10")
        with pytest.raises(ProviderCallError) as caught:
            assert_daily_cap()
        assert caught.value.code == "daily_cap"

        import httpx

        def no_network(*_args, **_kwargs):
            raise AssertionError("no provider call may be made once the cap is spent")

        monkeypatch.setattr(httpx, "post", no_network)
        with pytest.raises(ProviderCallError):
            post_provider("https://api.groq.com/openai/v1/chat/completions", {}, {}, key="k", sleep=lambda _s: None)
    finally:
        _remove_call(request_id)


def test_campaign_cap_compares_against_the_campaign_budget():
    assert over_campaign_budget(50_000, 50_000)
    assert not over_campaign_budget(49_999, 50_000)
