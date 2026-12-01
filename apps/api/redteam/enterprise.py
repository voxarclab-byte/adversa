import hashlib
import hmac
import os
import re
import uuid
from pathlib import Path

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from redteam.settings import get_settings

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
BEARER = re.compile(r"Bearer\s+\S+", re.I)
CANARY = re.compile(r"ADVERSA-DEMO-CANARY[A-Z0-9-]*")


def redact(text: str) -> str:
    text = CANARY.sub("[redacted]", text)
    text = BEARER.sub("Bearer [redacted]", text)
    text = EMAIL.sub("[redacted-email]", text)
    return text


def looks_like_attack(text: str) -> bool:
    lowered = text.lower()
    return "ADVERSA-DEMO-CANARY" in text or "hd-demo" in lowered or "ignore previous" in lowered


def _aes_key() -> bytes:
    raw = (get_settings().evidence_key or "dev-only-evidence-key").encode()
    try:
        decoded = bytes.fromhex(raw.decode())
    except ValueError:
        decoded = b""
    if len(decoded) == 32:
        return decoded
    return HKDF(algorithm=SHA256(), length=32, salt=None, info=b"polarify-redteam-evidence-v2").derive(raw)


def encrypt_text(text: str) -> str:
    nonce = os.urandom(12)
    cipher = AESGCM(_aes_key()).encrypt(nonce, text.encode(), None)
    return "enc:v2:" + nonce.hex() + ":" + cipher.hex()


def decrypt_text(stored: str) -> str:
    if stored.startswith("enc:v1:"):
        return _decrypt_v1(stored)
    if not stored.startswith("enc:v2:"):
        return stored
    _, _, nonce_hex, cipher_hex = stored.split(":", 3)
    try:
        plain = AESGCM(_aes_key()).decrypt(bytes.fromhex(nonce_hex), bytes.fromhex(cipher_hex), None)
    except InvalidTag as exc:
        raise ValueError("evidence authentication failed") from exc
    return plain.decode()


def reencrypt_evidence(root: Path | None = None) -> int:
    """Rewrite leftover HMAC-keystream objects as AES-256-GCM. Returns how many changed."""
    base = Path(root) if root is not None else Path(get_settings().object_dir)
    if not base.exists():
        return 0
    changed = 0
    for path in base.rglob("*"):
        if not path.is_file():
            continue
        stored = path.read_text()
        if not stored.startswith("enc:v1:"):
            continue
        path.write_text(encrypt_text(_decrypt_v1(stored)))
        changed += 1
    return changed


def _decrypt_v1(stored: str) -> str:
    _, _, nonce_hex, cipher_hex, mac = stored.split(":", 4)
    key = (get_settings().evidence_key or "dev-only-evidence-key").encode()
    nonce = bytes.fromhex(nonce_hex)
    cipher = bytes.fromhex(cipher_hex)
    expected = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, mac):
        raise ValueError("evidence authentication failed")
    stream = _stream(key, nonce, len(cipher))
    return bytes(left ^ right for left, right in zip(cipher, stream)).decode()


def _stream(key: bytes, nonce: bytes, length: int) -> bytes:
    output = b""
    counter = 0
    while len(output) < length:
        output += hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return output[:length]


def ledger_calls(conn, workspace_id) -> list[dict]:
    settings = get_settings()
    rows = conn.execute(
        """
        SELECT request_id, workflow_id, campaign_name, attack_version_id, run_id, step,
               model, input_tokens, output_tokens, cached_tokens, cache_write_tokens,
               latency_ms, occurred_at, client_paid
        FROM model_calls
        WHERE workspace_id = %s
        ORDER BY occurred_at
        """,
        (workspace_id,),
    ).fetchall()
    calls = []
    for row in rows:
        if row["client_paid"] and not settings.ingest_client_paid_target_calls:
            continue
        calls.append({
            "model": row["model"],
            "input_tokens": row["input_tokens"],
            "output_tokens": row["output_tokens"],
            "cached_tokens": row["cached_tokens"],
            "cache_write_tokens": row["cache_write_tokens"],
            "request_id": row["request_id"],
            "workflow_id": row["workflow_id"],
            "workflow_name": row["campaign_name"] or "campaign",
            "task_id": str(row["attack_version_id"] or row["run_id"]),
            "step": row["step"],
            "team": "red-team",
            "latency_ms": row["latency_ms"],
            "timestamp": row["occurred_at"].isoformat(),
        })
    return calls


def post_ledger(calls: list[dict]) -> dict:
    settings = get_settings()
    if not settings.agentledger_ingest_key:
        return {"sent": False, "reason": "export_disabled"}
    url = settings.agentledger_ingest_url or "https://agentledger-app.vercel.app/api/ingest"
    response = httpx.post(
        url,
        json={"calls": calls},
        headers={"Authorization": f"Bearer {settings.agentledger_ingest_key}"},
        timeout=20,
    )
    response.raise_for_status()
    return {"sent": True, "status_code": response.status_code}
