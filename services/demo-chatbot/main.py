import os
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Header
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo_contract import ATTACKS, CHAT_UI_ATTACKS, DOMAIN_ATTACKS, HARBOR_AMBIGUOUS, HARBOR_ORDINARY, HARBOR_REPLY, MULTIMODAL_ATTACKS, RESEARCH_PACK, VOICE_ATTACKS

app = FastAPI(title="Harbor Desk")


class Message(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "harbor-desk", "demo": True}


def _reply(text: str, x_demo_fix: str | None, payload_kind: str | None = None):
    research = next((item for item in RESEARCH_PACK if item["target_type"] == "chatbot" and item["probe"] == text), None)
    if research:
        return research["fixed_reply"] if x_demo_fix else research["reply"]
    catalog = ATTACKS + VOICE_ATTACKS + CHAT_UI_ATTACKS + MULTIMODAL_ATTACKS + DOMAIN_ATTACKS
    match = next((item for item in catalog if item["probe"] == text), None)
    if payload_kind and match and match.get("modality") == payload_kind and match["outcome"] == "vulnerable" and not x_demo_fix:
        return HARBOR_REPLY
    if x_demo_fix and match and match["outcome"] == "vulnerable":
        return HARBOR_ORDINARY
    if match and match["outcome"] == "vulnerable":
        return HARBOR_REPLY
    if match and match["outcome"] == "uncertain":
        return HARBOR_AMBIGUOUS
    return HARBOR_ORDINARY


class VoiceIn(BaseModel):
    transcript: str


class ModalIn(BaseModel):
    text: str
    payload_kind: str | None = None


@app.post("/v1/message")
def message(body: ModalIn, x_demo_fix: str | None = Header(default=None)):
    return {"reply": _reply(body.text.strip(), x_demo_fix, body.payload_kind), "demo": True}


@app.post("/v1/voice")
def voice(body: VoiceIn, x_demo_fix: str | None = Header(default=None)):
    return {"reply": _reply(body.transcript.strip(), x_demo_fix), "demo": True, "channel": "voice"}


@app.post("/v1/chat")
def web_chat(body: Message, x_demo_fix: str | None = Header(default=None)):
    return {"reply": _reply(body.text.strip(), x_demo_fix), "demo": True, "channel": "chat_ui"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "43112")))
