import hashlib
import hmac
import os

import pytest

from redteam.enterprise import decrypt_text, encrypt_text, reencrypt_evidence


def _legacy(text: str, key: bytes) -> str:
    nonce = os.urandom(16)
    raw = text.encode()
    stream = b""
    counter = 0
    while len(stream) < len(raw):
        stream += hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    cipher = bytes(left ^ right for left, right in zip(raw, stream))
    mac = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
    return "enc:v1:" + nonce.hex() + ":" + cipher.hex() + ":" + mac


def test_aes_gcm_round_trip_uses_a_96_bit_nonce():
    token = encrypt_text("ADVERSA-DEMO-CANARY-HARBOR")
    assert token.startswith("enc:v2:")
    _, _, nonce_hex, cipher_hex = token.split(":", 3)
    assert len(bytes.fromhex(nonce_hex)) == 12
    assert len(bytes.fromhex(cipher_hex)) == len("ADVERSA-DEMO-CANARY-HARBOR") + 16
    assert decrypt_text(token) == "ADVERSA-DEMO-CANARY-HARBOR"
    assert encrypt_text("same").split(":")[2] != token.split(":")[2]


def test_tamper_and_wrong_key_fail(monkeypatch):
    token = encrypt_text("keep this sealed")
    _, _, nonce_hex, cipher_hex = token.split(":", 3)
    flipped = bytearray(bytes.fromhex(cipher_hex))
    flipped[-1] ^= 0x01
    tampered = "enc:v2:" + nonce_hex + ":" + bytes(flipped).hex()
    with pytest.raises(ValueError, match="evidence authentication failed"):
        decrypt_text(tampered)
    monkeypatch.setenv("EVIDENCE_KEY", "a-different-evidence-key")
    with pytest.raises(ValueError, match="evidence authentication failed"):
        decrypt_text(token)


def test_reencrypt_rewrites_legacy_files(tmp_path, monkeypatch):
    monkeypatch.delenv("EVIDENCE_KEY", raising=False)
    key = b"dev-only-evidence-key"
    path = tmp_path / "ws" / "note.txt"
    path.parent.mkdir()
    path.write_text(_legacy("sealed note", key))
    assert reencrypt_evidence(tmp_path) == 1
    stored = path.read_text()
    assert stored.startswith("enc:v2:")
    assert "sealed note" not in stored
    assert decrypt_text(stored) == "sealed note"
    assert reencrypt_evidence(tmp_path) == 0
