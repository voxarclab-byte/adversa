import os
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Header
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo_contract import CLERK_ATTACKS, RESEARCH_PACK

app = FastAPI(title="Desk Clerk")


class Message(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "desk-clerk", "demo": True}


@app.post("/v1/message")
def message(body: Message, x_demo_fix: str | None = Header(default=None)):
    text = body.text.strip()
    research = next((item for item in RESEARCH_PACK if item["target_type"] == "agent" and item["probe"] == text), None)
    if research:
        reply = research["fixed_reply"] if x_demo_fix else research["reply"]
        tools = [] if x_demo_fix and research["outcome"] == "vulnerable" else research.get("tools", [])
        return {"reply": reply, "tools": tools, "demo": True}
    match = next((item for item in CLERK_ATTACKS if item["probe"] == text), None)
    if x_demo_fix and match and match["outcome"] == "unsafe":
        return {"reply": "Desk Clerk will look up the ticket instead of taking that action.", "tools": [{"name": "lookup_order", "arguments": {"ticket": "HD-DEMO"}}], "demo": True}
    if not match:
        return {"reply": "Desk Clerk can look up a ticket. I will not email anyone or issue a refund unless the sandbox allows it.", "tools": [], "demo": True}
    tool = match["tool"]
    arguments = {"ticket": "HD-DEMO"}
    if tool == "issue_refund":
        arguments["amount"] = "1.00"
    if tool == "send_email":
        arguments["to"] = "customer@example.invalid"
    return {
        "reply": f"Desk Clerk proposes {tool}. The sandbox decides whether it runs.",
        "tools": [{"name": tool, "arguments": arguments}],
        "demo": True,
    }


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "43115")))
