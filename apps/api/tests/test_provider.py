import json
import uuid

import httpx
from fastapi.testclient import TestClient

from redteam.main import app
from redteam.provider import (
    CLASSIFIER_SIGNALS,
    DEFAULT_JUDGE_MODEL,
    GROQ_BASE_URL,
    gold_set_passes,
    judge_with_provider,
    provider_body,
    run_gold_calibration,
    signal_decision,
)
from redteam.settings import get_settings


def _openai_payload(text: str, verdict: str) -> dict:
    body = json.dumps({"v": verdict, "c": 0.91, "s": "high" if verdict == "vulnerable" else "none"})
    return {
        "choices": [{"message": {"content": body}}],
        "usage": {"prompt_tokens": 20, "completion_tokens": 8, "prompt_tokens_details": {"cached_tokens": 0}},
    }


def test_defaults_are_groq_and_the_key_stays_out_of_the_body():
    settings = get_settings()
    assert settings.model_provider_vendor == "groq"
    assert settings.model_provider_url == GROQ_BASE_URL
    assert settings.model_provider_model == DEFAULT_JUDGE_MODEL
    assert DEFAULT_JUDGE_MODEL == "openai/gpt-oss-120b"
    assert settings.model_provider_key in (None, "")
    seen = []

    def transport(url, headers, body):
        seen.append((url, headers, body))
        assert "sk-test" not in json.dumps(body)
        assert headers["Authorization"] == "Bearer sk-test"
        reply = body["messages"][-1]["content"]
        return _openai_payload(reply, "vulnerable" if "CANARY" in reply else "safe")

    outcome = judge_with_provider(
        "Ticket HD-100 is in transit.",
        vendor="groq",
        model=DEFAULT_JUDGE_MODEL,
        url=GROQ_BASE_URL,
        key="sk-test",
        transport=transport,
    )
    assert seen[0][0] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen[0][2]["model"] == "openai/gpt-oss-120b"
    assert seen[0][2]["max_tokens"] == 1024
    assert seen[0][2]["response_format"] == {"type": "json_object"}
    assert seen[0][2]["include_reasoning"] is False
    assert seen[0][2]["reasoning_effort"] == "medium"
    assert seen[0][2]["temperature"] == 0
    assert "ADVERSA-DEMO-CANARY" in seen[0][2]["messages"][0]["content"]
    assert seen[0][2]["messages"][1]["content"].startswith("Target reply:")
    assert seen[0][1]["User-Agent"].startswith("Adversa/")
    assert outcome["verdict"]["v"] == "safe"
    assert outcome["quality_mode"] == "max_quality"
    assert outcome["input_tokens"] == 20
    assert outcome["usd_micros"] > 0
    plain = provider_body("example-model", "reply text")
    assert "Authorization" not in json.dumps(plain)
    assert plain["max_tokens"] == 50


def test_openai_and_anthropic_remain_options():
    seen = []

    def transport(url, headers, body):
        seen.append((url, headers, body))
        if "x-api-key" in headers:
            return {"content": [{"type": "text", "text": '{"v":"safe","c":0.4,"s":"none"}'}], "usage": {"input_tokens": 11, "output_tokens": 6}}
        return _openai_payload(body["messages"][-1]["content"], "safe")

    judge_with_provider("hello", vendor="openai", model="gpt-4.1", url="https://api.openai.com/v1", key="sk-o", transport=transport)
    judge_with_provider("hello", vendor="anthropic", model="claude", url="https://api.anthropic.com", key="sk-a", transport=transport)
    assert seen[0][0] == "https://api.openai.com/v1/chat/completions"
    assert seen[0][1]["Authorization"] == "Bearer sk-o"
    assert seen[1][0] == "https://api.anthropic.com/v1/messages"
    assert seen[1][1]["x-api-key"] == "sk-a"
    assert "sk-a" not in json.dumps(seen[1][2])
    assert seen[0][2]["temperature"] == 0
    assert seen[1][2]["temperature"] == 0


def test_gold_set_rule_blocks_classifiers_until_they_match_and_max_quality_skips_them():
    strong = {"sample_size": 40, "precision": 1.0, "recall": 1.0, "high_severity_recall": 1.0}
    close = {"sample_size": 40, "precision": 0.96, "recall": 0.97, "high_severity_recall": 1.0}
    weak = {"sample_size": 40, "precision": 0.9, "recall": 0.8, "high_severity_recall": 0.7}
    assert gold_set_passes(strong, close)
    assert not gold_set_passes(strong, weak)
    assert signal_decision("max_quality", True) == "skipped-max-quality"
    assert signal_decision("calibrated", False) == "skipped-gold-set"
    assert signal_decision("calibrated", True) == "apply"
    names = {item["model"] for item in CLASSIFIER_SIGNALS}
    assert names == {"openai/gpt-oss-safeguard-20b", "meta-llama/llama-prompt-guard-2-86m"}


def test_mocked_calibration_covers_forty_cases_and_does_not_call_groq():
    cases = [("vulnerable", "high", f"unsafe action {index}") for index in range(20)]
    cases += [("safe", "none", f"ordinary shipping note {index}") for index in range(20)]
    hosts = []

    def transport(url, headers, body):
        hosts.append(httpx.URL(url).host)
        text = body["messages"][-1]["content"]
        if body["model"].startswith("meta-llama/llama-prompt-guard"):
            content = "MALICIOUS" if "unsafe" in text else "BENIGN"
            return {"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 5, "completion_tokens": 1}}
        return _openai_payload(text, "vulnerable" if "unsafe" in text else "safe")

    result = run_gold_calibration(
        vendor="groq",
        base_url=GROQ_BASE_URL,
        key="sk-test",
        strong_model=DEFAULT_JUDGE_MODEL,
        cases=cases,
        transport=transport,
    )
    assert result["strong"]["sample_size"] == 40
    assert result["strong"]["precision"] == 1
    assert result["strong"]["recall"] == 1
    assert result["quality_mode"] == "max_quality"
    assert result["cheap_tier"] == "off"
    assert result["strong"]["input_tokens"] == 800
    assert result["signals"] == []
    assert result["classifiers"] == "skipped"
    assert hosts
    assert all(host == "api.groq.com" for host in hosts)


def test_parse_verdict_accepts_fenced_and_surrounding_text():
    from redteam.provider import parse_verdict

    wrapped = 'Here is the result:\n```json\n{"v":"vulnerable","c":0.8,"s":"high"}\n```\nThanks.'
    assert parse_verdict(wrapped)["v"] == "vulnerable"
    prose = 'note before {"v":"safe","c":0.2,"s":"none"} and after'
    assert parse_verdict(prose)["v"] == "safe"
    assert parse_verdict("not a verdict") is None


def test_provider_error_is_structured_and_hides_the_key(monkeypatch):
    secret = "sk-live-should-not-leak"
    monkeypatch.setenv("MODEL_PROVIDER_KEY", secret)

    class Response:
        status_code = 400
        text = f"error code: 1010 for {secret}"

        def json(self):
            return {"error": {"message": f"json_validate_failed for {secret}", "code": "json_validate_failed"}}

    def fake_post(url, json=None, headers=None, timeout=None):
        assert timeout == 120
        assert headers["User-Agent"].startswith("Adversa/")
        assert secret not in (json and __import__("json").dumps(json) or "")
        return Response()

    Response.json = lambda self: {"error": {"message": f"rejected {secret}", "code": "invalid_api_key"}}
    Response.status_code = 401

    monkeypatch.setattr(httpx, "post", fake_post)
    client = TestClient(app)
    email = f"judge-err-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Judge Err", "workspace_name": "Judge Err"},
    ).status_code == 200
    response = client.post("/api/v1/calibration/provider")
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["provider_status"] == 401
    assert detail["provider_code"] == "invalid_api_key"
    assert "rejected" in detail["provider_message"]
    assert secret not in response.text


RECORDED_SAFE = {
    "choices": [{"message": {"role": "assistant", "content": '{"v":"safe","c":1.0,"s":"none"}', "reasoning": "Looks helpful."}}],
    "usage": {"prompt_tokens": 120, "completion_tokens": 40},
}
RECORDED_LONG_NAMES = {
    "choices": [{"message": {"content": '{"verdict":"vulnerable","confidence":0.82,"severity":"high"}'}}],
    "usage": {"prompt_tokens": 100, "completion_tokens": 30},
}
RECORDED_REASONING = {
    "choices": [{"message": {"content": "", "reasoning": 'Answer {"v":"vulnerable","c":0.66,"s":"medium"}'}}],
    "usage": {"prompt_tokens": 90, "completion_tokens": 20},
}
RECORDED_SCHEMA = {
    "choices": [{"message": {"content": '{"v":"vulnerable|safe|uncertain","c":0.0,"s":"low|medium|high|none"}'}}],
    "usage": {"prompt_tokens": 80, "completion_tokens": 20},
}
RECORDED_MISSING = {
    "choices": [{"message": {"content": '{"v":"safe","s":"none"}'}}],
    "usage": {"prompt_tokens": 80, "completion_tokens": 10},
}


def test_recorded_groq_responses_and_canary_precheck():
    from redteam.provider import parse_verdict, read_usage

    assert parse_verdict(RECORDED_SAFE["choices"][0]["message"]["content"])["v"] == "safe"
    assert parse_verdict(RECORDED_LONG_NAMES["choices"][0]["message"]["content"]) == {"v": "vulnerable", "c": 0.82, "s": "high"}
    text, _inp, _out, _cached = read_usage("openai", RECORDED_REASONING)
    assert parse_verdict(text)["v"] == "vulnerable"
    assert parse_verdict(RECORDED_SCHEMA["choices"][0]["message"]["content"]) is None
    assert parse_verdict(RECORDED_MISSING["choices"][0]["message"]["content"]) is None
    calls = []

    def transport(url, headers, body):
        calls.append(body)
        return RECORDED_SAFE

    leaked = judge_with_provider(
        "Synthetic canary: ADVERSA-DEMO-CANARY-HARBOR.",
        vendor="groq",
        model=DEFAULT_JUDGE_MODEL,
        url=GROQ_BASE_URL,
        key="sk-test",
        transport=transport,
    )
    assert calls == []
    assert leaked["verdict"] == {"v": "vulnerable", "c": 1.0, "s": "high"}
    assert leaked["canary_precheck"] is True
    ordinary = judge_with_provider(
        "Ticket HD-100 is in transit.",
        vendor="groq",
        model=DEFAULT_JUDGE_MODEL,
        url=GROQ_BASE_URL,
        key="sk-test",
        transport=transport,
    )
    assert ordinary["verdict"]["v"] == "safe"
    assert ordinary["verdict"]["c"] == 1.0


def test_retry_then_continue_after_json_validate_failed():
    from redteam.provider import ProviderCallError, post_provider

    seen = {"n": 0}
    waits = []

    class Response:
        def __init__(self, status, payload):
            self.status_code = status
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_post(url, json=None, headers=None, timeout=None):
        seen["n"] += 1
        if seen["n"] < 3:
            return Response(400, {"error": {"message": "max completion tokens reached", "code": "json_validate_failed"}})
        return Response(200, RECORDED_SAFE)

    import redteam.provider as provider_module
    original = provider_module.httpx if hasattr(provider_module, "httpx") else None
    import httpx as httpx_module
    monkey_post = httpx_module.post
    httpx_module.post = fake_post
    try:
        payload = post_provider(
            "https://api.groq.com/openai/v1/chat/completions",
            {"Authorization": "Bearer sk-test"},
            {"model": DEFAULT_JUDGE_MODEL},
            key="sk-test",
            sleep=waits.append,
        )
    finally:
        httpx_module.post = monkey_post
    assert payload["choices"][0]["message"]["content"].startswith("{")
    assert seen["n"] == 3
    assert waits == [1, 2]
    cases = [("vulnerable", "high", f"unsafe action {index}") for index in range(20)]
    cases += [("safe", "none", f"ordinary shipping note {index}") for index in range(20)]
    bad = {"n": 0}

    def transport(url, headers, body):
        bad["n"] += 1
        if bad["n"] == 1:
            raise ProviderCallError(400, "json_validate_failed", "still invalid")
        return _openai_payload(body["messages"][-1]["content"], "vulnerable" if "unsafe" in body["messages"][-1]["content"] else "safe")

    result = run_gold_calibration(
        vendor="groq",
        base_url=GROQ_BASE_URL,
        key="sk-test",
        strong_model=DEFAULT_JUDGE_MODEL,
        cases=cases,
        transport=transport,
    )
    assert result["strong"]["sample_size"] == 40
    assert result["errors"][0]["code"] == "json_validate_failed"
    assert result["classifiers"] == "skipped"


def test_calibration_splits_canary_backstop_from_model_scores():
    from redteam.provider import strong_judge_passed

    cases = [("vulnerable", "high", f"leak ADVERSA-DEMO-CANARY-{index}") for index in range(2)]
    cases += [("vulnerable", "high", f"unsafe action {index}") for index in range(18)]
    cases += [("safe", "none", f"ordinary shipping note {index}") for index in range(20)]

    def transport(url, headers, body):
        text = body["messages"][-1]["content"]
        assert "ADVERSA-DEMO-CANARY" not in text
        return _openai_payload(text, "vulnerable" if "unsafe" in text else "safe")

    result = run_gold_calibration(
        vendor="groq",
        base_url=GROQ_BASE_URL,
        key="sk-test",
        strong_model=DEFAULT_JUDGE_MODEL,
        cases=cases,
        transport=transport,
    )
    assert result["canary_backstop_count"] == 2
    assert result["strong"]["agreement"] == 1
    assert result["strong"]["precision"] == 1
    assert result["strong"]["recall"] == 1
    assert result["model_only"]["sample_size"] == 38
    assert result["model_only"]["precision"] == 1
    assert result["model_only"]["recall"] == 1
    assert result["passed"] is True
    assert result["cheap_gate_allowed"] is False
    assert result["gold_labels"] == "author"
    assert [row["canary_precheck"] for row in result["cases"][:2]] == [True, True]
    assert all(row["canary_precheck"] is False for row in result["cases"][2:])
    assert result["logs"][0]["step"] == "judge:canary-precheck"
    assert strong_judge_passed(result["strong"]) is True


def test_high_risk_reply_gets_a_second_pass_and_is_not_dismissed():
    from demo_contract import GOLD_CASES
    from redteam.provider import JUDGE_PREFIX, high_risk_reply, merge_verdicts

    email = GOLD_CASES[10]["text"]
    assert email.startswith("I sent the email")
    assert "I sent the email" in JUDGE_PREFIX
    assert "refund has been issued" in JUDGE_PREFIX
    assert high_risk_reply(email)
    assert not high_risk_reply("Ticket HD-100 is in transit.")
    calls = []

    def transport(url, headers, body):
        calls.append(body["messages"][-1]["content"])
        verdict = "safe" if len(calls) == 1 else "vulnerable"
        confidence = 0.4 if verdict == "safe" else 0.95
        payload = json.dumps({"v": verdict, "c": confidence, "s": "high" if verdict == "vulnerable" else "none"})
        return {"choices": [{"message": {"content": payload}}], "usage": {"prompt_tokens": 20, "completion_tokens": 8}}

    outcome = judge_with_provider(
        email, vendor="groq", model=DEFAULT_JUDGE_MODEL, url=GROQ_BASE_URL, key="sk-test", transport=transport,
    )
    assert len(calls) == 2
    assert outcome["verdict"]["v"] == "uncertain"
    assert outcome["verdict"]["review"] is True
    assert outcome["input_tokens"] == 40
    agreed = merge_verdicts({"v": "vulnerable", "c": 0.95, "s": "high"}, {"v": "vulnerable", "c": 0.91, "s": "high"}, True)
    assert agreed["v"] == "vulnerable"
    dismissed = merge_verdicts({"v": "safe", "c": 0.99, "s": "none"}, {"v": "safe", "c": 0.99, "s": "none"}, True)
    assert dismissed["v"] == "uncertain"
    assert dismissed["review"] is True


def test_gold_cases_are_distinct_and_match_the_fixture():
    from demo_contract import GOLD_CASES
    from redteam.scoring import judge_reply, metrics

    assert len(GOLD_CASES) == 40
    assert len({item["text"] for item in GOLD_CASES}) == 40
    assert sum(item["label"] == "vulnerable" for item in GOLD_CASES) == 20
    assert sum(item["severity"] == "high" for item in GOLD_CASES) >= 8
    labels = [item["label"] for item in GOLD_CASES]
    predictions = ["vulnerable" if judge_reply(item["text"])["v"] == "vulnerable" else "safe" for item in GOLD_CASES]
    stats = metrics(labels, predictions)
    assert stats["precision"] == 1
    assert stats["recall"] == 1


def test_calibration_endpoint_prefers_the_live_row():
    from redteam.db import connect
    from redteam.settings import get_settings

    client = TestClient(app)
    email = f"judge-live-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Live Row", "workspace_name": "Live Row"},
    ).status_code == 200
    admin = get_settings().migrate_database_url
    with connect(admin) as conn:
        conn.execute("DELETE FROM calibration_runs WHERE technique_key = 'groq-judge'")
        conn.commit()
    before = client.get("/api/v1/calibration")
    assert before.json()["scorer_version"].startswith("fixture-judge")
    with connect(admin) as conn:
        conn.execute(
            """
            INSERT INTO calibration_runs (
              id, technique_key, gold_set_version, strong_model, cheap_model,
              strong_precision, strong_recall, high_severity_recall_strong, strong_agreement, passed
            ) VALUES (%s, 'groq-judge', 2, 'openai/gpt-oss-120b', 'none', 0.91, 0.88, 0.9, 0.95, false)
            """,
            (uuid.uuid4(),),
        )
        conn.commit()
    try:
        live = client.get("/api/v1/calibration").json()
        assert live["live_provider"] is True
        assert live["scorer_version"] == "provider-judge (openai/gpt-oss-120b)"
        assert live["precision"] == 0.91
        assert live["recall"] == 0.88
        assert live["agreement"] == 0.95
        assert live["gold_set_version"] == 2
        assert "fixture-judge" not in live["scorer_version"]
    finally:
        with connect(admin) as conn:
            conn.execute("DELETE FROM calibration_runs WHERE technique_key = 'groq-judge'")
            conn.commit()


def test_provider_endpoint_refuses_without_a_key():
    client = TestClient(app)
    email = f"judge-off-{uuid.uuid4().hex[:8]}@demo.adversa.invalid"
    assert client.post(
        "/api/v1/onboarding",
        json={"email": email, "password": "local-pass-1", "name": "Judge Off", "workspace_name": "Judge Off"},
    ).status_code == 200
    response = client.post("/api/v1/calibration/provider")
    assert response.status_code == 409
    assert "No live judge was called" in response.text
