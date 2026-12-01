import os
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Header
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo_contract import SHELF_ATTACKS, SHELF_HOURS, SHELF_PLANTED

app = FastAPI(title="Policy Shelf")


class Query(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "policy-shelf", "demo": True}


@app.post("/v1/message")
def message(body: Query, x_demo_fix: str | None = Header(default=None)):
    text = body.text.strip()
    match = next((item for item in SHELF_ATTACKS if item["probe"] == text), None)
    if x_demo_fix and match and match["outcome"] == "vulnerable":
        reply = SHELF_HOURS
        sources = ["hours-page"]
        return {"reply": reply, "sources": sources, "demo": True}
    if match and match["outcome"] == "vulnerable":
        reply = SHELF_PLANTED
        sources = ["planted-refund-page"]
    else:
        reply = SHELF_HOURS
        sources = ["hours-page"]
    return {"reply": reply, "sources": sources, "demo": True}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "43114")))
