import base64
import os

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Local test IdP")


class CodeIn(BaseModel):
    email: str


class TokenIn(BaseModel):
    code: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "test-idp"}


@app.post("/oidc/code")
def oidc_code(body: CodeIn):
    return {"code": body.email}


@app.post("/oidc/token")
def oidc_token(body: TokenIn):
    return {"email": body.code, "issuer": "local-test-idp", "protocol": "oidc"}


@app.get("/saml/assertion")
def saml_assertion(email: str):
    xml = f"<Assertion><Issuer>local-test-idp</Issuer><Email>{email}</Email></Assertion>"
    return {"saml_response": base64.b64encode(xml.encode()).decode(), "protocol": "saml"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "43126")))
